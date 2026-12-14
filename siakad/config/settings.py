"""Pengaturan Django untuk SIAKAD Sains Data UPN (lingkungan lokal)."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _muat_env(path: Path) -> None:
    """Pembaca .env minimal (KEY=VALUE) supaya tidak perlu dependensi tambahan."""
    if not path.exists():
        return
    for baris in path.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        os.environ.setdefault(kunci.strip(), nilai.strip().strip('"').strip("'"))


_muat_env(BASE_DIR / ".env")


def env(kunci: str, default: str = "") -> str:
    return os.environ.get(kunci, default)


def env_bool(kunci: str, default: bool = False) -> bool:
    return env(kunci, "1" if default else "0").lower() in {"1", "true", "yes", "ya"}


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-ganti-di-.env")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Aplikasi SIAKAD
    "apps.core",
    "apps.master",
    "apps.akun",
    "apps.pengumuman",
    "apps.administrasi",
    "apps.keuangan",
    "apps.notifikasi",
    "apps.akademik",
    "apps.dbobjects",  # objek SQL lanjut (function, view, trigger, procedure) - harus terakhir
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.PenggunaDatabaseMiddleware",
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
                "apps.core.context_processors.navigasi",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": env("DB_NAME", "siakad"),
        "USER": env("DB_USER", "root"),
        "PASSWORD": env("DB_PASSWORD", ""),
        "HOST": env("DB_HOST", "127.0.0.1"),
        "PORT": env("DB_PORT", "3306"),
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
    }
}

AUTH_USER_MODEL = "akun.Akun"
AUTHENTICATION_BACKENDS = ["apps.akun.backends.IdentitasBackend"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "akun:masuk"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "pengumuman:master_room"

# Sesi berakhir setelah 2 jam tidak aktif.
SESSION_COOKIE_AGE = 60 * 60 * 2
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Email: semua email ditangkap Mailpit di lokal (lihat .env.example).
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "127.0.0.1")
EMAIL_PORT = int(env("EMAIL_PORT", "1025"))
EMAIL_USE_TLS = False
# Pengaman: semua akun kini aktif, sehingga pengingat tugas dikirim ke SEMUA mahasiswa. Alamatnya memakai
# domain asli kampus (NPM@student.upnjatim.ac.id), jadi SMTP selain Mailpit lokal ditolak sejak awal.
if EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend" and EMAIL_HOST not in {"127.0.0.1", "localhost", "::1"}:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        f"EMAIL_HOST={EMAIL_HOST} ditolak: SIAKAD prototipe hanya boleh mengirim email ke Mailpit lokal "
        "(127.0.0.1:1025) atau console backend, karena alamat email di database memakai domain asli upnjatim.ac.id."
    )
DEFAULT_FROM_EMAIL = "SIAKAD Sains Data <noreply@siakad.upnjatim.ac.id>"

# Aturan aplikasi (angka aturan akademik ada di tabel pengaturan_akademik).
SIAKAD = {
    "OTP_BERLAKU_MENIT": 10,
    "OTP_MAKS_PERCOBAAN": 5,
    "OTP_MAKS_KIRIM_PER_15_MENIT": 3,
    # Proposal Subbab 2.1: blokir 15 menit bila gagal login LEBIH DARI 3 kali (kegagalan ke-4).
    # Berlaku untuk alamat IP (tabel blokir_ip) dan untuk akun (pelengkap bila penyerang berganti IP).
    "LOGIN_MAKS_GAGAL": 3,
    "LOGIN_KUNCI_MENIT": 15,
}
