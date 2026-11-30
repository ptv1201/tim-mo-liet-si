from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from community import mod_api, views

router = DefaultRouter()
router.register("posts", views.PostViewSet, basename="post")
router.register("comments", views.CommentViewSet, basename="comment")
router.register("notifications", views.NotificationViewSet, basename="notification")
router.register("matches", views.MyMatchViewSet, basename="match")
router.register("records", mod_api.RecordViewSet, basename="record")
router.register("mod/posts", mod_api.ModPostViewSet, basename="mod-post")
router.register("mod/matches", mod_api.ModMatchViewSet, basename="mod-match")
router.register("mod/reports", mod_api.ModReportViewSet, basename="mod-report")
router.register("mod/contact-requests", mod_api.ModContactRequestViewSet, basename="mod-contact")
router.register("contact-requests", views.ContactRequestViewSet, basename="contact-request")
router.register("admin/users", mod_api.AdminUserViewSet, basename="admin-user")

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
    path("api/roles/", views.roles),
    path("api/rules/", views.rules),
    path("api/search/", mod_api.search),
    path("api/mod/summary/", mod_api.mod_summary),
    path("api/mod/matching/", mod_api.matching_run),
    path("api/mod/import/", mod_api.import_excel),
    path("api/mod/data-jobs/", mod_api.data_jobs_view),
    path("api/app-config/", views.app_config),
    path("api/health/", views.health),
    path("api/", include(router.urls)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
