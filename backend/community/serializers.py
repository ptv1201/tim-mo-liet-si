from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from matching.models import MatchPair

from .models import Comment, ContactRequest, Notification, Post, PostFile, PostImage, Profile, ProviderRole
from .roles import role_of

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    display_name = serializers.CharField(max_length=80)
    role = serializers.ChoiceField(choices=ProviderRole.choices, default=ProviderRole.RELATIVE)
    accept_terms = serializers.BooleanField()

    def validate_email(self, v):
        v = v.lower().strip()
        if User.objects.filter(username=v).exists():
            raise serializers.ValidationError("Email đã được đăng ký.")
        return v

    def validate_password(self, v):
        validate_password(v)
        return v

    def validate_accept_terms(self, v):
        if not v:
            raise serializers.ValidationError("Bạn cần đồng ý điều khoản và chính sách dữ liệu cá nhân.")
        return v

    def create(self, data):
        user = User.objects.create_user(username=data["email"], email=data["email"], password=data["password"])
        Profile.objects.create(user=user, display_name=data["display_name"], role=data["role"],
                               accepted_terms_at=timezone.now())
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class MeSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    system_role = serializers.SerializerMethodField(help_text="user | moderator | admin")

    class Meta:
        model = Profile
        fields = ["email", "display_name", "phone", "role", "fcm_token", "system_role"]
        extra_kwargs = {"fcm_token": {"write_only": True}}

    def get_system_role(self, obj):
        return role_of(obj.user)


class AuthorSerializer(serializers.Serializer):
    """Chỉ lộ id, tên hiển thị và vai trò; không bao giờ lộ email/số điện thoại."""
    id = serializers.IntegerField()
    display_name = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()

    def get_display_name(self, user):
        return getattr(getattr(user, "profile", None), "display_name", "Ẩn danh")

    def get_role(self, user):
        return getattr(getattr(user, "profile", None), "role", "")


class PostImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostImage
        fields = ["id", "image", "caption", "created_at"]


class PostFileSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = PostFile
        fields = ["id", "file", "original_name", "url", "size", "status", "status_label", "note",
                  "imported_records", "skipped_duplicates", "created_at"]


class CommentSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "post", "parent", "author", "body", "scam_flag", "created_at", "updated_at"]
        read_only_fields = ["post", "scam_flag"]

    def validate_parent(self, parent):
        post = self.context.get("post")
        if parent and post and parent.post_id != post.pk:
            raise serializers.ValidationError("Bình luận cha không thuộc bài này.")
        return parent


class PostSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    images = PostImageSerializer(many=True, read_only=True)
    files = PostFileSerializer(many=True, read_only=True)
    comment_count = serializers.IntegerField(read_only=True)
    is_owner = serializers.SerializerMethodField()
    contact_mode = serializers.SerializerMethodField(help_text="owner | link | none (luật D11)")

    class Meta:
        model = Post
        exclude = ["search_text", "scam_keywords", "reviewed_by"]
        read_only_fields = ["author", "scam_flag", "created_at", "updated_at",
                            "review_status", "reviewed_at", "review_note"]
        extra_kwargs = {"contact_info": {"write_only": True}}

    def get_is_owner(self, obj):
        req = self.context.get("request")
        return bool(req and req.user.is_authenticated and req.user.pk == obj.author_id)

    def get_contact_mode(self, obj):
        from .contact import post_contact_mode
        return post_contact_mode(obj)

    def validate(self, data):
        kind = data.get("kind") or getattr(self.instance, "kind", None)
        name = data.get("martyr_name", getattr(self.instance, "martyr_name", ""))
        body = data.get("body", getattr(self.instance, "body", ""))
        if not (name or body):
            raise serializers.ValidationError("Cần ít nhất họ tên liệt sĩ hoặc nội dung mô tả.")
        if kind == Post.Kind.PROVIDING:
            if not (data.get("cemetery") or getattr(self.instance, "cemetery", "") or body):
                raise serializers.ValidationError({"cemetery": "Bài cung cấp thông tin cần tên nghĩa trang hoặc mô tả vị trí."})
        if data.get("status") == Post.Status.HIDDEN:
            raise serializers.ValidationError({"status": "Không thể tự đặt trạng thái này."})
        for f in ("birth_year", "death_year", "enlist_year"):
            y = data.get(f)
            if y and not 1880 <= y <= timezone.now().year:
                raise serializers.ValidationError({f: "Năm không hợp lệ."})
        return data


class NotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ["id", "kind", "title", "body", "data", "is_read", "created_at"]

    def get_is_read(self, obj):
        return obj.read_at is not None


class MyMatchSerializer(serializers.ModelSerializer):
    """Cặp khớp đã gửi cho người dùng: chỉ lộ thông tin bài của phía bên kia, không lộ liên hệ."""
    my_post = serializers.SerializerMethodField()
    other = serializers.SerializerMethodField()
    my_consent = serializers.SerializerMethodField()
    other_contact_mode = serializers.SerializerMethodField(help_text="owner | link | none (luật D11)")
    next_steps = serializers.SerializerMethodField()

    class Meta:
        model = MatchPair
        fields = ["id", "score", "llm_reason", "notified_at", "my_post", "other", "my_consent", "contact_shared_at",
                  "other_contact_mode", "next_steps"]

    def _sides(self, obj):
        user = self.context["request"].user
        a, b = obj.item_a, obj.item_b
        if a.post_id and a.post.author_id == user.pk:
            return a, b, obj.consent_a
        return b, a, obj.consent_b

    def get_my_post(self, obj):
        mine, _, _ = self._sides(obj)
        return {"id": mine.post_id, "title": mine.post.title} if mine.post_id else None

    def get_other(self, obj):
        _, other, _ = self._sides(obj)
        if other.post_id:
            p = other.post
            return {"type": "post", "id": p.pk, "title": p.title, "martyr_name": p.martyr_name,
                    "cemetery": p.cemetery, "grave_location": p.grave_location, "url": p.external_url}
        r = other.record
        return {"type": "record", "id": r.pk, "martyr_name": r.full_name, "cemetery": r.cemetery,
                "grave_location": r.grave_location, "source": r.source, "hometown": r.hometown, "url": r.source_url}

    def get_my_consent(self, obj):
        return self._sides(obj)[2]

    def get_other_contact_mode(self, obj):
        from .contact import post_contact_mode, record_contact_mode
        _, other, _ = self._sides(obj)
        return post_contact_mode(other.post) if other.post_id else record_contact_mode(other.record)

    def get_next_steps(self, obj):
        from .contact import next_steps
        _, other, _ = self._sides(obj)
        return [] if other.post_id else next_steps(other.record)


class ContactRequestSerializer(serializers.ModelSerializer):
    """Phía người dùng: KHÔNG có số điện thoại/email của bất kỳ ai."""
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    target = serializers.SerializerMethodField()
    requester_name = serializers.SerializerMethodField()
    direction = serializers.SerializerMethodField(help_text="sent | received")
    shared_contact = serializers.SerializerMethodField(help_text="Liên hệ bên kia, chỉ có sau khi kiểm duyệt chuyển")

    class Meta:
        model = ContactRequest
        fields = ["id", "kind", "kind_label", "status", "status_label", "message", "relation", "target",
                  "requester_name", "direction", "created_at", "owner_responded_at", "handled_at", "mod_note",
                  "shared_contact"]

    def get_shared_contact(self, obj):
        from .contact import shared_contact
        req = self.context.get("request")
        return shared_contact(obj, req.user) if req and req.user.is_authenticated else ""

    def get_target(self, obj):
        if obj.post_id:
            return {"type": "post", "id": obj.post_id, "title": obj.post.title}
        return {"type": "record", "id": obj.record_id, "title": obj.record.full_name, "source": obj.record.source}

    def get_requester_name(self, obj):
        return getattr(getattr(obj.requester, "profile", None), "display_name", "Ẩn danh")

    def get_direction(self, obj):
        req = self.context.get("request")
        return "sent" if req and obj.requester_id == req.user.pk else "received"
