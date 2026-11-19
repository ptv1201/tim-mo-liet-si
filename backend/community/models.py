from django.conf import settings
from django.db import models
from django.utils import timezone

from matching.normalize import norm, scam_hits

User = settings.AUTH_USER_MODEL


class ProviderRole(models.TextChoices):
    """Vai trò của người dùng/người cung cấp thông tin (theo phân tích nghiệp vụ)."""
    RELATIVE = "relative", "Thân nhân liệt sĩ"
    VETERAN = "veteran", "Cựu chiến binh"
    WITNESS = "witness", "Nhân chứng"
    CARETAKER = "caretaker", "Người quản lý nghĩa trang/khu mộ"
    VOLUNTEER = "volunteer", "Tình nguyện viên"
    OTHER = "other", "Khác"


class ReviewStatus(models.TextChoices):
    PENDING = "pending", "Chờ kiểm duyệt"
    APPROVED = "approved", "Đã duyệt"
    REJECTED = "rejected", "Bị từ chối"


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField("tên hiển thị", max_length=80)
    # Số điện thoại không bao giờ trả về qua API công khai; chỉ admin trung gian thấy.
    phone = models.CharField("số điện thoại", max_length=20, blank=True)
    role = models.CharField("vai trò", max_length=12, choices=ProviderRole.choices, default=ProviderRole.RELATIVE)
    fcm_token = models.CharField(max_length=512, blank=True)
    accepted_terms_at = models.DateTimeField("đồng ý điều khoản lúc", null=True, blank=True)

    class Meta:
        verbose_name = "hồ sơ người dùng"
        verbose_name_plural = "hồ sơ người dùng"

    def __str__(self):
        return self.display_name


class Post(models.Model):
    class Kind(models.TextChoices):
        SEEKING = "seeking", "Thân nhân tìm mộ"
        PROVIDING = "providing", "Cung cấp thông tin mộ"

    class Status(models.TextChoices):
        ACTIVE = "active", "Đang tìm/đang mở"
        RESOLVED = "resolved", "Đã tìm thấy"
        HIDDEN = "hidden", "Đã ẩn"

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    kind = models.CharField("loại bài", max_length=12, choices=Kind.choices)
    status = models.CharField("trạng thái", max_length=10, choices=Status.choices, default=Status.ACTIVE)
    title = models.CharField("tiêu đề", max_length=200)
    body = models.TextField("nội dung", blank=True)
    poster_role = models.CharField("vai trò người đăng", max_length=12, choices=ProviderRole.choices,
                                   default=ProviderRole.RELATIVE)
    # Thông tin liên hệ người đăng tự cung cấp: chỉ người kiểm duyệt thấy
    contact_info = models.CharField("thông tin liên hệ (riêng tư)", max_length=200, blank=True)

    # --- Kiểm duyệt trước khi đưa vào kho tìm kiếm ---
    review_status = models.CharField("kiểm duyệt", max_length=10, choices=ReviewStatus.choices,
                                     default=ReviewStatus.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField("ghi chú kiểm duyệt", max_length=500, blank=True)

    # --- Bài nhập từ nguồn ngoài (VD nhóm Facebook): ghi rõ nguồn, chống nhập trùng ---
    external_source = models.CharField("nguồn ngoài", max_length=200, blank=True)
    external_ref = models.CharField("mã bài ở nguồn ngoài", max_length=100, blank=True, db_index=True)
    external_url = models.URLField("link bài gốc", max_length=500, blank=True)

    # --- Thông tin liệt sĩ (dùng chung cho cả hai loại form) ---
    martyr_name = models.CharField("họ tên liệt sĩ", max_length=120, blank=True)
    aliases = models.CharField("tên gọi khác", max_length=200, blank=True)
    birth_year = models.PositiveSmallIntegerField("năm sinh", null=True, blank=True)
    hometown_commune = models.CharField("quê quán - xã", max_length=100, blank=True)
    hometown_district = models.CharField("quê quán - huyện", max_length=100, blank=True)
    hometown_province = models.CharField("quê quán - tỉnh", max_length=100, blank=True)
    father_name = models.CharField("tên cha", max_length=120, blank=True)
    mother_name = models.CharField("tên mẹ", max_length=120, blank=True)
    unit = models.CharField("đơn vị", max_length=200, blank=True)
    rank = models.CharField("cấp bậc", max_length=80, blank=True)
    position = models.CharField("chức vụ", max_length=120, blank=True)
    enlist_date = models.CharField("ngày nhập ngũ", max_length=40, blank=True)
    enlist_year = models.PositiveSmallIntegerField("năm nhập ngũ", null=True, blank=True)
    death_year = models.PositiveSmallIntegerField("năm hy sinh", null=True, blank=True)
    death_date = models.CharField("ngày hy sinh", max_length=40, blank=True)
    death_place = models.CharField("nơi hy sinh", max_length=200, blank=True)
    death_reason = models.CharField("lý do hy sinh", max_length=200, blank=True)
    known_burial = models.CharField("nơi an táng đã biết", max_length=200, blank=True)

    # --- Chỉ dùng cho bài cung cấp thông tin ---
    cemetery = models.CharField("nghĩa trang", max_length=200, blank=True)
    grave_location = models.CharField("vị trí mộ (khu/hàng/số)", max_length=120, blank=True)
    inscription = models.TextField("thông tin trên bia", blank=True)
    gps_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # --- Di vật & lời kể (đưa vào dữ liệu tìm kiếm) ---
    relics = models.TextField("di vật", blank=True, help_text="Di vật chôn cùng hoặc còn giữ: tăng, bi đông, bút, thư…")
    burial_story = models.TextField("lời kể về vị trí chôn cất", blank=True,
                                    help_text="Lời kể của đồng đội/nhân chứng: địa hình, mốc, cách chôn…")

    # --- Chuẩn hóa để tìm kiếm & kiểm duyệt ---
    search_text = models.TextField(editable=False, blank=True)
    scam_flag = models.BooleanField("nghi lừa đảo", default=False)
    scam_keywords = models.CharField(max_length=300, blank=True, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "bài đăng"
        verbose_name_plural = "bài đăng"
        indexes = [models.Index(fields=["kind", "status"])]

    @property
    def is_public(self) -> bool:
        return self.review_status == ReviewStatus.APPROVED and self.status != self.Status.HIDDEN

    def __str__(self):
        return f"#{self.pk} {self.title}"

    TEXT_FIELDS = (
        "title", "body", "martyr_name", "aliases", "hometown_commune", "hometown_district",
        "hometown_province", "father_name", "mother_name", "unit", "death_place",
        "known_burial", "cemetery", "grave_location", "inscription", "rank", "position",
        "death_reason", "relics", "burial_story",
    )

    def full_text(self) -> str:
        return "\n".join(str(getattr(self, f) or "") for f in self.TEXT_FIELDS)

    def save(self, *args, **kwargs):
        text = self.full_text()
        years = " ".join(str(y) for y in (self.birth_year, self.death_year, self.enlist_year) if y)
        self.search_text = " " + norm(text + " " + years) + " "  # đệm khoảng trắng để lọc theo từ
        hits = scam_hits(self.title + " " + self.body)
        self.scam_flag = self.scam_flag or bool(hits)
        if hits:
            self.scam_keywords = ", ".join(hits)[:300]
        super().save(*args, **kwargs)


class PostImage(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="posts/%Y/%m/")
    caption = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ảnh"
        verbose_name_plural = "ảnh"


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="comments")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies")
    body = models.TextField("nội dung")
    is_hidden = models.BooleanField("đã ẩn", default=False)
    scam_flag = models.BooleanField("nghi lừa đảo", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "bình luận"
        verbose_name_plural = "bình luận"

    def __str__(self):
        return self.body[:60]

    def save(self, *args, **kwargs):
        self.scam_flag = self.scam_flag or bool(scam_hits(self.body))
        super().save(*args, **kwargs)


class Report(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Chờ xử lý"
        ACTIONED = "actioned", "Đã xử lý"
        DISMISSED = "dismissed", "Bỏ qua"

    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports")
    post = models.ForeignKey(Post, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    comment = models.ForeignKey(Comment, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField("lý do", max_length=500)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "báo cáo vi phạm"
        verbose_name_plural = "báo cáo vi phạm"


class Block(models.Model):
    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocking")
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocked_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blocker", "blocked")


class Notification(models.Model):
    class Kind(models.TextChoices):
        COMMENT = "comment", "Bình luận mới"
        REPLY = "reply", "Phản hồi"
        MATCH = "match", "Kết quả khớp đã duyệt"
        CONTACT = "contact", "Kết nối liên hệ"
        SYSTEM = "system", "Hệ thống"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    pushed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "thông báo"
        verbose_name_plural = "thông báo"

    def mark_read(self):
        if not self.read_at:
            self.read_at = timezone.now()
            self.save(update_fields=["read_at"])
