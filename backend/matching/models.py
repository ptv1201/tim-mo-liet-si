from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


class MartyrRecord(models.Model):
    """Bản ghi liệt sĩ nhập từ nguồn bên ngoài, kèm nguồn gốc của dữ kiện.

    Mỗi bản ghi giữ: nội dung gốc (raw), giá trị đã chuẩn hóa (qua MatchItem),
    ai cung cấp, thời điểm thu thập, đường dẫn bản gốc và trạng thái xác minh.
    """

    class SourceKind(models.TextChoices):
        OFFICIAL = "official", "Nguồn chính thống (cơ quan nhà nước)"
        COMMUNITY = "community", "Nguồn cộng đồng (website, nhóm tình nguyện)"

    class Verification(models.TextChoices):
        UNVERIFIED = "unverified", "Chưa xác minh"
        VERIFIED = "verified", "Đã xác minh"
        DISPUTED = "disputed", "Có sai lệch/tranh chấp"

    full_name = models.CharField("họ tên", max_length=120)
    aliases = models.CharField("tên gọi khác", max_length=200, blank=True)
    birth_year = models.PositiveSmallIntegerField("năm sinh", null=True, blank=True)
    hometown = models.CharField("quê quán", max_length=300, blank=True)
    unit = models.CharField("đơn vị", max_length=200, blank=True)
    rank = models.CharField("cấp bậc", max_length=80, blank=True)
    position = models.CharField("chức vụ", max_length=120, blank=True)
    enlist_date = models.CharField("ngày nhập ngũ", max_length=40, blank=True)
    death_year = models.PositiveSmallIntegerField("năm hy sinh", null=True, blank=True)
    death_date = models.CharField("ngày hy sinh", max_length=40, blank=True)
    death_reason = models.CharField("lý do hy sinh", max_length=300, blank=True)
    death_place = models.CharField("nơi hy sinh", max_length=500, blank=True)
    cemetery = models.CharField("nơi an táng", max_length=500, blank=True)
    grave_location = models.CharField("vị trí mộ", max_length=120, blank=True)
    relics = models.TextField("di vật", blank=True)
    burial_story = models.TextField("lời kể về vị trí chôn cất", blank=True)
    father_name = models.CharField("tên cha", max_length=120, blank=True)
    mother_name = models.CharField("tên mẹ", max_length=120, blank=True)
    relatives = models.CharField("người thân (nguyên văn)", max_length=300, blank=True)

    # --- Nguồn gốc dữ kiện ---
    source = models.CharField("nguồn dữ liệu", max_length=200)
    source_ref = models.CharField("mã trong nguồn", max_length=100, blank=True)
    source_url = models.URLField("đường dẫn bản gốc", max_length=500, blank=True)
    source_kind = models.CharField("loại nguồn", max_length=10, choices=SourceKind.choices, default=SourceKind.OFFICIAL)
    reporting_org = models.CharField("đơn vị tiếp nhận thông tin", max_length=200, blank=True)
    provider_name = models.CharField("người cung cấp", max_length=120, blank=True)
    provider_role = models.CharField("vai trò người cung cấp", max_length=12, blank=True)
    provider_birth_year = models.PositiveSmallIntegerField("năm sinh người cung cấp", null=True, blank=True)
    provider_detail = models.CharField("cấp bậc/chức vụ/đơn vị người cung cấp", max_length=300, blank=True)
    # Liên hệ người cung cấp: chỉ người kiểm duyệt thấy, không trả qua API công khai
    provider_phone = models.CharField("điện thoại người cung cấp (riêng tư)", max_length=60, blank=True)
    provider_address = models.CharField("địa chỉ người cung cấp (riêng tư)", max_length=300, blank=True)
    raw = models.JSONField("nội dung gốc", default=dict, blank=True)
    # Mã băm nội dung dòng nguồn: nạp lại file thì dòng giống hệt được bỏ qua, chỉ dòng mới/đổi được ghi
    row_hash = models.CharField("mã băm dòng nguồn", max_length=64, blank=True)
    collected_at = models.DateTimeField("thời điểm thu thập", null=True, blank=True)
    verification = models.CharField("trạng thái xác minh", max_length=10, choices=Verification.choices,
                                    default=Verification.UNVERIFIED, db_index=True)
    verified_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    verification_note = models.CharField("ghi chú xác minh", max_length=500, blank=True)

    search_text = models.TextField(editable=False, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        verbose_name = "bản ghi liệt sĩ (nguồn)"
        verbose_name_plural = "bản ghi liệt sĩ (nguồn)"
        unique_together = ("source", "source_ref")
        ordering = ["full_name"]
        indexes = [models.Index(fields=["full_name"], name="record_full_name_idx")]  # sắp xếp nhanh trên 600k dòng

    def __str__(self):
        return f"{self.full_name} ({self.source})"

    SEARCH_FIELDS = ("full_name", "aliases", "hometown", "unit", "rank", "position", "death_place",
                     "death_reason", "cemetery", "grave_location", "relics", "burial_story", "relatives")

    def save(self, *args, **kwargs):
        from .normalize import norm
        text = " ".join(str(getattr(self, f) or "") for f in self.SEARCH_FIELDS)
        years = " ".join(str(y) for y in (self.birth_year, self.death_year) if y)
        self.search_text = " " + norm(text + " " + years) + " "
        super().save(*args, **kwargs)

    def full_text(self) -> str:
        return "\n".join(
            str(x or "") for x in (self.full_name, self.aliases, self.hometown, self.unit,
                                    self.cemetery, self.grave_location, self.birth_year, self.death_year)
        )


class SourceType(models.TextChoices):
    POST = "post", "Bài đăng"
    COMMENT = "comment", "Bình luận"
    RECORD = "record", "Bản ghi nguồn"


class Extraction(models.Model):
    """Kết quả trích xuất cho MỘT nội dung, tính đúng một lần cho mỗi content_hash."""

    source_type = models.CharField(max_length=8, choices=SourceType.choices)
    source_id = models.PositiveBigIntegerField()
    content_hash = models.CharField(max_length=64)
    extractor_version = models.CharField(max_length=40)
    entities = models.JSONField(default=dict)
    used_llm = models.BooleanField(default=False)
    relevant = models.BooleanField(default=True, help_text="False = bình luận không chứa thông tin (cảm ơn, chia buồn…)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("source_type", "source_id")
        verbose_name = "trích xuất"
        verbose_name_plural = "trích xuất"


class Case(models.Model):
    """Hồ sơ một liệt sĩ: gom các bài, bình luận, bản ghi nói về cùng một người."""

    title = models.CharField(max_length=200)
    summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "hồ sơ liệt sĩ"
        verbose_name_plural = "hồ sơ liệt sĩ"

    def __str__(self):
        return f"Hồ sơ #{self.pk}: {self.title}"


class MatchItem(models.Model):
    """Một đối tượng tham gia so khớp (bài đăng hoặc bản ghi nguồn) với các khóa đã chuẩn hóa.

    Hồ sơ của một bài = trường form + thông tin trích từ bài + từ các bình luận của bài.
    `version` là băm của các khóa; đổi version nghĩa là phải tìm ứng viên lại.
    """

    class Kind(models.TextChoices):
        SEEKING = "seeking", "Tìm mộ"
        PROVIDING = "providing", "Cung cấp"
        RECORD = "record", "Bản ghi nguồn"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    post = models.OneToOneField("community.Post", null=True, blank=True, on_delete=models.CASCADE, related_name="match_item")
    record = models.OneToOneField(MartyrRecord, null=True, blank=True, on_delete=models.CASCADE, related_name="match_item")
    case = models.ForeignKey(Case, null=True, blank=True, on_delete=models.SET_NULL, related_name="items")

    norm_name = models.CharField(max_length=120, blank=True, db_index=True)
    given_name = models.CharField(max_length=30, blank=True, db_index=True)
    aliases = models.JSONField(default=list)
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True, db_index=True)
    death_year = models.PositiveSmallIntegerField(null=True, blank=True)
    # dạng "|ha-noi|ninh-binh|" để lọc bằng contains trên mọi CSDL
    province_keys = models.CharField(max_length=200, blank=True, db_index=True)
    old_provinces = models.JSONField(default=list, help_text="Tỉnh cũ (trước 2025) để so khớp chính xác")
    district = models.CharField(max_length=100, blank=True)
    commune = models.CharField(max_length=100, blank=True)
    units = models.JSONField(default=list)
    parents = models.JSONField(default=list)
    cemetery = models.CharField(max_length=200, blank=True)

    version = models.CharField(max_length=64)
    dirty = models.BooleanField(default=True, db_index=True)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "đối tượng so khớp"
        verbose_name_plural = "đối tượng so khớp"

    def __str__(self):
        src = f"bài #{self.post_id}" if self.post_id else f"bản ghi #{self.record_id}"
        return f"{self.norm_name or '(chưa rõ tên)'} – {src}"

    @property
    def province_set(self) -> set[str]:
        return {p for p in self.province_keys.split("|") if p}

    @property
    def all_names(self) -> list[str]:
        return [n for n in [self.norm_name, *self.aliases] if n]


class MatchPair(models.Model):
    class Status(models.TextChoices):
        AUTO_LOW = "auto_low", "Điểm thấp (tự động)"
        PENDING = "pending", "Chờ duyệt"
        APPROVED = "approved", "Đã duyệt"
        REJECTED = "rejected", "Từ chối"
        NOTIFIED = "notified", "Đã gửi thông báo"

    class Verdict(models.TextChoices):
        LIKELY = "likely", "Có khả năng cùng người"
        UNSURE = "unsure", "Chưa chắc"
        UNLIKELY = "unlikely", "Có lẽ khác người"

    # Luôn lưu item_a.id < item_b.id để không trùng cặp
    item_a = models.ForeignKey(MatchItem, on_delete=models.CASCADE, related_name="pairs_as_a")
    item_b = models.ForeignKey(MatchItem, on_delete=models.CASCADE, related_name="pairs_as_b")
    version_a = models.CharField(max_length=64)
    version_b = models.CharField(max_length=64)
    scorer_version = models.CharField(max_length=20)
    score = models.FloatField(db_index=True)
    score_breakdown = models.JSONField(default=dict)
    llm_verdict = models.CharField(max_length=10, choices=Verdict.choices, blank=True)
    llm_reason = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, db_index=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField("ghi chú người duyệt", blank=True)
    notified_at = models.DateTimeField(null=True, blank=True)
    # Đồng ý chia sẻ liên hệ (chỉ áp dụng cho bên là bài đăng có tác giả)
    consent_a = models.BooleanField(default=False)
    consent_b = models.BooleanField(default=False)
    contact_shared_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("item_a", "item_b")
        ordering = ["-score"]
        verbose_name = "cặp khớp"
        verbose_name_plural = "cặp khớp"
        constraints = [models.CheckConstraint(condition=models.Q(item_a__lt=models.F("item_b")), name="pair_ordered")]

    def __str__(self):
        return f"Cặp #{self.pk} ({self.score:.0f} điểm)"


class CaseMember(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="members")
    item = models.OneToOneField(MatchItem, on_delete=models.CASCADE, related_name="membership")
    confidence = models.FloatField(default=0)
    confirmed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    via_pair = models.ForeignKey(MatchPair, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)


class AuditLog(models.Model):
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=50)
    target_type = models.CharField(max_length=30)
    target_id = models.PositiveBigIntegerField()
    detail = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "nhật ký thao tác"
        verbose_name_plural = "nhật ký thao tác"


class JobState(models.Model):
    key = models.CharField(max_length=50, unique=True)
    value = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)


class ImageReading(models.Model):
    """Kết quả DeepSeek đọc MỘT ảnh đính kèm bài đăng (giấy báo tử, lý lịch, bia mộ, danh sách mộ…).

    Đọc đúng một lần cho mỗi ảnh (theo mã băm nội dung + phiên bản lời nhắc). Ảnh mờ hoặc không có thông tin
    hữu ích thì useful=False và không dùng tiếp. Chữ đọc được đã được che số điện thoại/email/số tài khoản.
    """

    class Kind(models.TextChoices):
        DEATH_NOTICE = "giay_bao_tu", "Giấy báo tử"
        PROFILE = "ly_lich", "Lý lịch / giấy tờ cá nhân"
        GRAVE = "bia_mo", "Bia mộ"
        LIST = "danh_sach", "Danh sách mộ / liệt sĩ / nghĩa trang"
        OTHER_DOC = "giay_to_khac", "Giấy tờ khác"
        NOT_USEFUL = "khong_huu_ich", "Không có thông tin hữu ích"

    image = models.OneToOneField("community.PostImage", on_delete=models.CASCADE, related_name="reading")
    content_hash = models.CharField(max_length=64)
    version = models.CharField(max_length=20)
    kind = models.CharField(max_length=14, choices=Kind.choices)
    readable = models.BooleanField(default=False, help_text="False = ảnh mờ / không đọc được chữ")
    useful = models.BooleanField(default=False)
    text = models.TextField("chữ đọc được (đã che dữ liệu cá nhân)", blank=True)
    persons = models.JSONField(default=list, blank=True)
    note = models.CharField(max_length=300, blank=True)
    imported_records = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ảnh đã đọc"
        verbose_name_plural = "ảnh đã đọc"
