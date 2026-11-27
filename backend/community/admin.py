from django.contrib import admin

from matching.services import log_action

from .models import Comment, ContactRequest, Notification, Post, PostImage, Profile, Report


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["display_name", "user", "phone", "accepted_terms_at"]
    search_fields = ["display_name", "user__email", "phone"]


class PostImageInline(admin.TabularInline):
    model = PostImage
    extra = 0


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    fields = ["author", "body", "is_hidden", "scam_flag", "created_at"]
    readonly_fields = ["author", "created_at"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "kind", "status", "martyr_name", "hometown_province", "scam_flag", "created_at"]
    list_filter = ["kind", "status", "scam_flag"]
    search_fields = ["title", "martyr_name", "aliases", "body", "search_text"]
    readonly_fields = ["scam_keywords", "created_at", "updated_at"]
    inlines = [PostImageInline, CommentInline]
    actions = ["hide_posts", "unhide_posts", "clear_scam_flag"]
    fieldsets = [
        (None, {"fields": ["author", "kind", "status", "title", "body", "scam_flag", "scam_keywords"]}),
        ("Thông tin liệt sĩ", {"fields": [
            "martyr_name", "aliases", "birth_year", ("hometown_commune", "hometown_district", "hometown_province"),
            ("father_name", "mother_name"), "unit", "enlist_year", ("death_year", "death_date"), "death_place",
            "known_burial",
        ]}),
        ("Thông tin mộ (bài cung cấp)", {"fields": ["cemetery", "grave_location", "inscription", ("gps_lat", "gps_lng")]}),
        ("Thời gian", {"fields": ["created_at", "updated_at"]}),
    ]

    @admin.action(description="Ẩn bài đã chọn")
    def hide_posts(self, request, qs):
        for p in qs:
            p.status = Post.Status.HIDDEN
            p.save()
            log_action(request.user, "post_hide", p)

    @admin.action(description="Hiện lại bài đã chọn")
    def unhide_posts(self, request, qs):
        for p in qs:
            p.status = Post.Status.ACTIVE
            p.save()
            log_action(request.user, "post_unhide", p)

    @admin.action(description="Bỏ cờ nghi lừa đảo")
    def clear_scam_flag(self, request, qs):
        for p in qs:
            log_action(request.user, "post_clear_scam", p)
        qs.update(scam_flag=False)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["id", "post", "author", "short", "scam_flag", "is_hidden", "created_at"]
    list_filter = ["scam_flag", "is_hidden"]
    search_fields = ["body"]
    actions = ["hide"]

    @admin.display(description="Nội dung")
    def short(self, obj):
        return obj.body[:80]

    @admin.action(description="Ẩn bình luận đã chọn")
    def hide(self, request, qs):
        for c in qs:
            c.is_hidden = True
            c.save()
            log_action(request.user, "comment_hide", c)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["id", "status", "reporter", "post", "comment", "reason", "created_at"]
    list_filter = ["status"]
    list_editable = ["status"]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "kind", "title", "pushed", "read_at", "created_at"]
    list_filter = ["kind", "pushed"]


@admin.register(ContactRequest)
class ContactRequestAdmin(admin.ModelAdmin):
    """Yêu cầu liên hệ từ kết quả tìm kiếm: người kiểm duyệt xem liên hệ hai bên rồi bấm chuyển/đóng."""
    list_display = ["id", "status", "requester", "post", "record", "message", "created_at"]
    list_filter = ["status"]
    readonly_fields = ["requester", "post", "record", "message", "requester_contact", "relation",
                       "owner_responded_at", "handled_by", "handled_at", "created_at"]
    actions = ["forward"]

    @admin.action(description="Đánh dấu đã chuyển liên hệ")
    def forward(self, request, qs):
        from .contact import ContactError, mod_act
        for req in qs:
            try:
                mod_act(req, request.user, "forwarded")
            except ContactError as e:
                self.message_user(request, f"#{req.pk}: {e}")
