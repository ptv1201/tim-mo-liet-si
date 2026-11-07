from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from community import views

router = DefaultRouter()
router.register("posts", views.PostViewSet, basename="post")
router.register("comments", views.CommentViewSet, basename="comment")
router.register("notifications", views.NotificationViewSet, basename="notification")
router.register("matches", views.MyMatchViewSet, basename="match")

admin.site.site_header = "Tìm mộ liệt sĩ – Kiểm duyệt"
admin.site.site_title = "Kiểm duyệt"
admin.site.index_title = "Bảng điều khiển"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/register/", views.register),
    path("api/auth/login/", views.login),
    path("api/auth/logout/", views.logout),
    path("api/me/", views.MeView.as_view()),
    path("api/users/<int:user_id>/block/", views.block_user),
    path("api/provinces/", views.provinces),
    path("api/health/", views.health),
    path("api/", include(router.urls)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
