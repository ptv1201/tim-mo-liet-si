from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.html import format_html

from .models import AuditLog, Case, CaseMember, Extraction, JobState, MartyrRecord, MatchItem, MatchPair
from .presenters import compare_rows, pair_kind, pair_rules, side
from .services import ModerationError, approve, mark_contact_shared, reject, send_notification


@admin.register(MartyrRecord)
class MartyrRecordAdmin(admin.ModelAdmin):
    list_display = ["full_name", "hometown", "death_year", "cemetery", "provider_name", "verification", "source"]
    search_fields = ["full_name", "aliases", "hometown", "cemetery", "provider_name", "search_text"]
    list_filter = ["verification", "source_kind", "source", "provider_role"]
    readonly_fields = ["raw", "search_text", "created_at", "updated_at"]
    actions = ["mark_verified", "mark_disputed"]

    @admin.action(description="Đánh dấu đã xác minh")
    def mark_verified(self, request, qs):
        qs.update(verification=MartyrRecord.Verification.VERIFIED, verified_by=request.user)

    @admin.action(description="Đánh dấu có sai lệch")
    def mark_disputed(self, request, qs):
        qs.update(verification=MartyrRecord.Verification.DISPUTED, verified_by=request.user)


@admin.register(MatchPair)
class MatchPairAdmin(admin.ModelAdmin):
    list_display = ["id", "score_badge", "status", "llm_verdict", "side_a", "side_b", "reviewed_by", "updated_at"]
    list_filter = ["status", "llm_verdict"]
    search_fields = ["item_a__norm_name", "item_b__norm_name"]
    list_select_related = ["item_a__post", "item_b__post", "item_a__record", "item_b__record", "reviewed_by"]

    def get_queryset(self, request):
        return super().get_queryset(request).order_by("-score")

    def changelist_view(self, request, extra_context=None):
        # Mặc định mở hàng chờ duyệt
        if not request.GET and request.path == reverse("admin:matching_matchpair_changelist"):
            return redirect(request.path + "?status__exact=pending")
        from community.roles import is_admin
        from . import runner
        extra_context = {**(extra_context or {}), "can_run_matching": is_admin(request.user)}
        if extra_context["can_run_matching"]:
            extra_context["matching_status"] = runner.status()
        return super().changelist_view(request, extra_context)

    def run_matching_view(self, request):
        """Nút "Chạy quét so khớp" (chỉ quản trị viên)."""
        from community.roles import is_admin
        from . import runner
        if request.method == "POST" and is_admin(request.user) and request.POST.get("mode") == "cancel":
            runner.cancel(request.user)
            messages.info(request, "Đã gửi lệnh dừng. Lượt quét sẽ dừng sau vài giây; phần đã quét được giữ.")
        elif request.method == "POST" and is_admin(request.user):
            started, _ = runner.start(request.user, request.POST.get("mode", "quick"))
            if started:
                messages.success(request, "Đã bắt đầu quét so khớp. Tải lại trang sau ít phút để xem kết quả.")
            else:
                messages.warning(request, "Đang có một lượt quét chạy, vui lòng đợi.")
        elif not is_admin(request.user):
            messages.error(request, "Chỉ quản trị viên mới chạy được quét so khớp.")
        return redirect("admin:matching_matchpair_changelist")

    @admin.display(description="Điểm", ordering="score")
    def score_badge(self, obj):
        color = "#1a7f37" if obj.score >= 80 else "#9a6700" if obj.score >= 60 else "#6e7781"
        return format_html('<b style="color:{}">{}</b>', color, f"{obj.score:.0f}")

    @admin.display(description="Bên A")
    def side_a(self, obj):
        return str(obj.item_a)

    @admin.display(description="Bên B")
    def side_b(self, obj):
        return str(obj.item_b)

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        return [
            path("<int:pk>/review/", self.admin_site.admin_view(self.review_view), name="matching_matchpair_review"),
            path("run-matching/", self.admin_site.admin_view(self.run_matching_view), name="matching_matchpair_run"),
        ] + super().get_urls()

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return redirect("admin:matching_matchpair_review", pk=object_id)

    def review_view(self, request, pk):
        pair = get_object_or_404(MatchPair.objects.select_related(
            "item_a__post__author__profile", "item_b__post__author__profile", "item_a__record", "item_b__record"), pk=pk)
        if request.method == "POST":
            if not self.has_change_permission(request, pair):
                messages.error(request, "Bạn không có quyền duyệt.")
                return redirect(request.path)
            act, note = request.POST.get("action"), request.POST.get("note", "").strip()
            try:
                if act == "approve":
                    approve(pair, request.user, note)
                    messages.success(request, "Đã duyệt và gom vào hồ sơ liệt sĩ.")
                elif act == "approve_notify":
                    approve(pair, request.user, note)
                    n = send_notification(pair, request.user)
                    messages.success(request, f"Đã duyệt và gửi thông báo cho {n} người.")
                elif act == "notify":
                    n = send_notification(pair, request.user)
                    messages.success(request, f"Đã gửi thông báo cho {n} người.")
                elif act == "reject":
                    reject(pair, request.user, note)
                    messages.success(request, "Đã từ chối. Cặp này sẽ không được đề xuất lại.")
                elif act == "contact_shared":
                    mark_contact_shared(pair, request.user, provider_consent=bool(request.POST.get("provider_consent")))
                    messages.success(request, "Đã ghi nhận chuyển liên hệ.")
            except ModerationError as e:
                messages.error(request, str(e))
                return redirect(request.path)
            nxt = MatchPair.objects.filter(status=MatchPair.Status.PENDING).order_by("-score").first()
            if act != "contact_shared" and nxt:
                return redirect("admin:matching_matchpair_review", pk=nxt.pk)
            return redirect(request.path)

        a, b = side(pair.item_a), side(pair.item_b)
        for s_ in (a, b):
            if s_["type"] == "post":
                s_["url"] = reverse("admin:community_post_change", args=[s_["id"]])
            else:
                s_["url"] = reverse("admin:matching_martyrrecord_change", args=[s_["id"]])
        rows = compare_rows(pair, a, b)
        contacts = None
        if pair.status == MatchPair.Status.NOTIFIED:
            contacts = []
            for it, consent in ((pair.item_a, pair.consent_a), (pair.item_b, pair.consent_b)):
                if it.post_id:
                    u = it.post.author
                    prof = getattr(u, "profile", None)
                    contacts.append({"name": getattr(prof, "display_name", u.username), "email": u.email,
                                     "phone": getattr(prof, "phone", ""), "consent": consent})
                elif it.record_id:
                    r = it.record
                    contacts.append({"name": f"Người cung cấp: {r.provider_name or r.source}", "email": "",
                                     "phone": r.provider_phone or "(không có – chỉ có thông tin mộ)",
                                     "consent": None, "record": True})
        ctx = {
            **self.admin_site.each_context(request), "title": f"Duyệt cặp khớp #{pair.pk}", "pair": pair,
            "a": a, "b": b, "rows": rows, "opts": self.model._meta, "contacts": contacts,
            "history": AuditLog.objects.filter(target_type="matchpair", target_id=pair.pk).select_related("actor"),
            "pending_count": MatchPair.objects.filter(status=MatchPair.Status.PENDING).count(),
            "pair_kind": pair_kind(pair), "rules": pair_rules(pair),
        }
        return render(request, "admin/matching/review.html", ctx)


class CaseMemberInline(admin.TabularInline):
    model = CaseMember
    extra = 0
    readonly_fields = ["item", "confidence", "confirmed_by", "via_pair", "created_at"]
    can_delete = False


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "member_count", "updated_at"]
    search_fields = ["title"]
    readonly_fields = ["summary"]
    inlines = [CaseMemberInline]

    @admin.display(description="Số nguồn")
    def member_count(self, obj):
        return obj.members.count()


@admin.register(MatchItem)
class MatchItemAdmin(admin.ModelAdmin):
    list_display = ["id", "kind", "norm_name", "birth_year", "province_keys", "case", "dirty", "active"]
    list_filter = ["kind", "dirty", "active"]
    search_fields = ["norm_name"]
    readonly_fields = [f.name for f in MatchItem._meta.fields]


@admin.register(Extraction)
class ExtractionAdmin(admin.ModelAdmin):
    list_display = ["source_type", "source_id", "extractor_version", "used_llm", "relevant", "updated_at"]
    list_filter = ["source_type", "used_llm", "relevant"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "target_type", "target_id"]
    list_filter = ["action"]
    readonly_fields = ["created_at", "actor", "action", "target_type", "target_id", "detail"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(JobState)
class JobStateAdmin(admin.ModelAdmin):
    """Trạng thái tác vụ và cấu hình: "app_config" (cấu hình app), "manual_run" (lượt quét), "llm_usage" (chi phí LLM)…"""
    list_display = ["key", "updated_at"]
    readonly_fields = ["updated_at"]
