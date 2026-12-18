"""Cấu hình Django cho backend "Tìm mộ liệt sĩ".

Mọi giá trị nhạy cảm đọc từ biến môi trường (xem .env.example).
Không có DATABASE_URL thì dùng SQLite để chạy thử nhanh trên máy.
"""
import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes", "on")


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework.authtoken",
    "community",
    "matching",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=600
    )
}
IS_POSTGRES = DATABASES["default"]["ENGINE"].endswith("postgresql")
if not IS_POSTGRES:
    # SQLite chỉ cho một bên ghi một lúc; mặc định chờ khóa 5 giây thì lượt quét nền bị "database is locked"
    # khi người kiểm duyệt đang duyệt trên app. Chờ tới 30 giây.
    DATABASES["default"].setdefault("OPTIONS", {})["timeout"] = 30
    # Chế độ WAL: lượt quét giữ con trỏ đọc hàng giờ; ở chế độ mặc định, đang có người đọc thì tiến trình khác
    # (máy chủ app, lệnh tay) không ghi được và hai bên khóa chéo nhau -> "database is locked" dù đã chờ 30 giây.
    # WAL cho phép đọc và ghi song song (chỉ còn ghi-ghi phải xếp hàng).
    DATABASES["default"]["OPTIONS"]["init_command"] = "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_PAGINATION_CLASS": "community.pagination.Pagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon": "60/min", "user": "120/min", "login": "10/min", "contact": "20/hour"},
}

# --- So khớp -----------------------------------------------------------------
MATCHING = {
    # Điểm (0-100) từ đó cặp được đưa vào hàng chờ duyệt
    "PENDING_THRESHOLD": float(os.environ.get("MATCH_PENDING_THRESHOLD", 60)),
    # Ngưỡng thấp hơn cho job quét lại ban đêm
    "NIGHTLY_THRESHOLD": float(os.environ.get("MATCH_NIGHTLY_THRESHOLD", 50)),
    # Hai bản ghi nguồn bị coi là nghi trùng (cần người duyệt xác nhận trước khi gộp)
    "DUPLICATE_THRESHOLD": float(os.environ.get("MATCH_DUPLICATE_THRESHOLD", 85)),
    # Vùng "sát ngưỡng" mới gọi LLM xếp hạng lại
    "LLM_RERANK_BAND": (50.0, 80.0),
    "MAX_CANDIDATES": 50,
    "SCORER_VERSION": "score-v9",  # v9: tên khác dấu (M28), khoảng cách nơi hy sinh ↔ nghĩa trang (M29)
    # Số ảnh bài đăng mới đọc bằng DeepSeek mỗi lượt quét (0 = tắt). ~$0,0005/ảnh
    # TẠM DỪNG đọc ảnh (04/12/2026, theo yêu cầu chủ dự án): mặc định 0; đọc tiếp thì đặt lại 30
    "IMAGES_PER_RUN": int(os.environ.get("MATCH_IMAGES_PER_RUN", 0)),
    # Số file đính kèm / link file chia sẻ trong bài được tải và nạp mỗi lượt quét (0 = tắt). Không tốn phí AI.
    "FILES_PER_RUN": int(os.environ.get("MATCH_FILES_PER_RUN", 5)),
}

# --- DeepSeek (tùy chọn). Không có API key thì chỉ dùng tầng luật -------------
DEEPSEEK = {
    "API_KEY": os.environ.get("DEEPSEEK_API_KEY", ""),
    "BASE_URL": os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    "MODEL": os.environ.get("DEEPSEEK_MODEL", "deepseek-flash"),
    "TIMEOUT": 60,
}

# --- Firebase Cloud Messaging (tùy chọn) --------------------------------------
# Đường dẫn tới file service-account JSON; để trống thì chỉ lưu thông báo trong DB.
FCM_CREDENTIALS_FILE = os.environ.get("FCM_CREDENTIALS_FILE", "")

# Kiểm duyệt trước: bài mới chỉ hiện công khai và vào kho so khớp sau khi được duyệt
POST_PREMODERATION = env_bool("POST_PREMODERATION", True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}

if not DEBUG and SECRET_KEY.startswith("dev-only"):
    raise RuntimeError("Cần đặt DJANGO_SECRET_KEY khi chạy production")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
