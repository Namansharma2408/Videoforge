from pathlib import Path
import os
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("VF_DATA_DIR", BASE_DIR / "data"))
SECRET_KEY = "videoforge-local-only"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "videoforge.dashboard.urls"
MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.jinja2.Jinja2",
        "APP_DIRS": True,
    },
]
INSTALLED_APPS = ["videoforge"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DATA_DIR / "videoforge.sqlite3", "OPTIONS": {"transaction_mode": "IMMEDIATE"}}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
