from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from matching.models import MatchPair
from matching.places import PROVINCES
from matching.services import ModerationError, give_consent

from .models import Block, Comment, Notification, Post, PostImage, Profile, ProviderRole, Report, ReviewStatus
from .roles import is_moderator
from .search import apply_filters, apply_text_query
from .notify import notify, notify_moderators_new_post
from .serializers import (
    CommentSerializer, LoginSerializer, MeSerializer, MyMatchSerializer, NotificationSerializer,
    PostImageSerializer, PostSerializer, RegisterSerializer,
)

User = get_user_model()

SCAM_WARNING = (
    "Cảnh giác lừa đảo: không chuyển tiền, đặt cọc hay trả phí cho bất kỳ ai hứa chỉ mộ. "
    "Mọi kết quả khớp trên ứng dụng đều miễn phí và được người kiểm duyệt xác nhận."
)


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS or obj.author_id == request.user.pk


def _blocked_ids(user):
    if not user.is_authenticated:
        return []
    return list(Block.objects.filter(blocker=user).values_list("blocked_id", flat=True))


# --- Tài khoản ---------------------------------------------------------------
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register(request):
    s = RegisterSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    user = s.save()
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key}, status=status.HTTP_201_CREATED)


class LoginThrottle(AnonRateThrottle):
    scope = "login"  # giới hạn thử mật khẩu theo IP


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([LoginThrottle])
def login(request):
    s = LoginSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    user = authenticate(username=s.validated_data["email"].lower().strip(), password=s.validated_data["password"])
    if user is None:
        return Response({"detail": "Email hoặc mật khẩu không đúng."}, status=status.HTTP_400_BAD_REQUEST)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key})


class MeView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        profile, _ = Profile.objects.get_or_create(user=self.request.user, defaults={"display_name": self.request.user.username})
        return profile

    def destroy(self, request, *args, **kwargs):
        # Quyền xóa dữ liệu theo Nghị định 13/2023: xóa tài khoản kéo theo bài, bình luận, thông báo
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# --- Bài đăng ----------------------------------------------------------------
class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        qs = Post.objects.select_related("author__profile").prefetch_related("images").annotate(
            comment_count=Count("comments", filter=Q(comments__is_hidden=False))
        )
        # Công khai: chỉ bài đã duyệt và không bị ẩn. Tác giả luôn thấy bài của mình; kiểm duyệt viên thấy tất cả.
        if not is_moderator(user):
            visible = Q(review_status=ReviewStatus.APPROVED) & ~Q(status=Post.Status.HIDDEN)
            if user.is_authenticated:
                visible |= Q(author=user)
            qs = qs.filter(visible)
        qs = qs.exclude(author_id__in=_blocked_ids(user))
        p = self.request.query_params
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("poster_role"):
            qs = qs.filter(poster_role=p["poster_role"])
        if p.get("mine") == "1" and user.is_authenticated:
            qs = qs.filter(author=user)
        qs = apply_filters(qs, p, year_fields=("birth_year", "death_year", "enlist_year"))
        return apply_text_query(qs, p.get("q", ""), "-created_at")

    def perform_create(self, serializer):
        auto = is_moderator(self.request.user) or not settings.POST_PREMODERATION
        post = serializer.save(
            author=self.request.user,
            review_status=ReviewStatus.APPROVED if auto else ReviewStatus.PENDING,
        )
        if not auto:
            notify_moderators_new_post(post)

    def perform_update(self, serializer):
        # Sửa nội dung bài đã duyệt thì phải duyệt lại trước khi hiện công khai
        if settings.POST_PREMODERATION and not is_moderator(self.request.user):
            serializer.save(review_status=ReviewStatus.PENDING)
        else:
            serializer.save()

    def list(self, request, *args, **kwargs):
        resp = super().list(request, *args, **kwargs)
        resp.data["warning"] = SCAM_WARNING
        return resp

    @action(detail=True, methods=["get", "post"], permission_classes=[permissions.IsAuthenticatedOrReadOnly])
    def comments(self, request, pk=None):
        post = self.get_object()
        if request.method == "GET":
            qs = post.comments.filter(is_hidden=False).exclude(author_id__in=_blocked_ids(request.user))
            qs = qs.select_related("author__profile")
            page = self.paginate_queryset(qs)
            return self.get_paginated_response(CommentSerializer(page, many=True).data)
        s = CommentSerializer(data=request.data, context={"post": post, "request": request})
        s.is_valid(raise_exception=True)
        if Block.objects.filter(blocker=post.author, blocked=request.user).exists():
            return Response({"detail": "Bạn không thể bình luận bài này."}, status=status.HTTP_403_FORBIDDEN)
        c = s.save(post=post, author=request.user)
        name = getattr(getattr(request.user, "profile", None), "display_name", "Ai đó")
        notify(post.author, Notification.Kind.COMMENT, f"{name} đã bình luận bài của bạn",
               c.body[:150], actor=request.user, post_id=post.pk, comment_id=c.pk)
        if c.parent and c.parent.author_id != post.author_id:
            notify(c.parent.author, Notification.Kind.REPLY, f"{name} đã phản hồi bình luận của bạn",
                   c.body[:150], actor=request.user, post_id=post.pk, comment_id=c.pk)
        return Response(CommentSerializer(c).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser],
            permission_classes=[permissions.IsAuthenticated])
    def images(self, request, pk=None):
        post = self.get_object()
        if post.author_id != request.user.pk:
            return Response(status=status.HTTP_403_FORBIDDEN)
        if post.images.count() >= 10:
            return Response({"detail": "Tối đa 10 ảnh mỗi bài."}, status=status.HTTP_400_BAD_REQUEST)
        s = PostImageSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(post=post)
        return Response(s.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def report(self, request, pk=None):
        post = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"reason": "Cần nêu lý do."}, status=status.HTTP_400_BAD_REQUEST)
        Report.objects.create(reporter=request.user, post=post, reason=reason[:500])
        return Response({"detail": "Đã gửi báo cáo. Cảm ơn bạn."}, status=status.HTTP_201_CREATED)


class CommentViewSet(mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    queryset = Comment.objects.filter(is_hidden=False)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def report(self, request, pk=None):
        comment = get_object_or_404(Comment, pk=pk)
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"reason": "Cần nêu lý do."}, status=status.HTTP_400_BAD_REQUEST)
        Report.objects.create(reporter=request.user, comment=comment, reason=reason[:500])
        return Response({"detail": "Đã gửi báo cáo."}, status=status.HTTP_201_CREATED)


@api_view(["POST", "DELETE"])
@permission_classes([permissions.IsAuthenticated])
def block_user(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if target == request.user:
        return Response({"detail": "Không thể tự chặn."}, status=status.HTTP_400_BAD_REQUEST)
    if request.method == "DELETE":
        Block.objects.filter(blocker=request.user, blocked=target).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    Block.objects.get_or_create(blocker=request.user, blocked=target)
    return Response({"detail": "Đã chặn người dùng."}, status=status.HTTP_201_CREATED)


# --- Thông báo & cặp khớp ----------------------------------------------------
class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        self.get_queryset().get(pk=pk).mark_read()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["post"])
    def read_all(self, request):
        from django.utils import timezone
        self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["get"])
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(read_at__isnull=True).count()})


class MyMatchViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = MyMatchSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        u = self.request.user
        return MatchPair.objects.filter(status=MatchPair.Status.NOTIFIED).filter(
            Q(item_a__post__author=u) | Q(item_b__post__author=u)
        ).select_related("item_a__post", "item_b__post", "item_a__record", "item_b__record")

    @action(detail=True, methods=["post"])
    def consent(self, request, pk=None):
        pair = self.get_object()
        try:
            give_consent(pair, request.user)
        except ModerationError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(pair).data)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def provinces(request):
    return Response([{"code": k, "name": v} for k, v in PROVINCES.items()])


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def roles(request):
    """Danh sách vai trò người cung cấp thông tin, để app hiển thị lựa chọn."""
    return Response([{"code": c, "name": n} for c, n in ProviderRole.choices])


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def app_config(request):
    """Cấu hình app do máy chủ quyết định (phiên bản tối thiểu, lời khuyên đăng bài, thông báo chung)."""
    from .app_config import get_config
    return Response(get_config())


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    return Response({"ok": True})

