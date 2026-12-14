"""Pengaturan Django untuk SIAKAD Sains Data UPN (lingkungan lokal)."""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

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


def env_list(kunci: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(kunci, default).split(",") if item.strip()]


def _hostname(nilai: str) -> str:
    """Ambil hostname saja dari env Vercel/URL (https://foo.vercel.app -> foo.vercel.app)."""
    nilai = (nilai or "").strip().rstrip("/")
    if not nilai:
        return ""
    parsed = urlparse(nilai if "://" in nilai else f"//{nilai}")
    return parsed.hostname or nilai


# VERCEL=1 selalu di-set Vercel saat build dan runtime (termasuk preview).
ON_VERCEL = bool(env("VERCEL") or env("VERCEL_ENV"))

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-ganti-di-.env")
DEBUG = env_bool("DJANGO_DEBUG", not ON_VERCEL)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

# Domain deployment Vercel berubah-ubah (production + preview), jadi tambahkan otomatis.
if ON_VERCEL:
    ALLOWED_HOSTS.append(".vercel.app")
    for _kunci in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        _host = _hostname(env(_kunci))
        if _host:
            ALLOWED_HOSTS.append(_host)
ALLOWED_HOSTS = list(dict.fromkeys(ALLOWED_HOSTS))

# Django memeriksa header Origin untuk request POST lewat HTTPS.
CSRF_TRUSTED_ORIGINS = [o.rstrip("/") for o in env_list("DJANGO_CSRF_TRUSTED_ORIGINS")]
if ON_VERCEL:
    CSRF_TRUSTED_ORIGINS.append("https://*.vercel.app")
    for _kunci in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        _host = _hostname(env(_kunci))
        if _host:
            CSRF_TRUSTED_ORIGINS.append(f"https://{_host}")
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(CSRF_TRUSTED_ORIGINS))

# Vercel meneruskan skema asli lewat X-Forwarded-Proto.
if ON_VERCEL or not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if not DEBUG:
    SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)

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

_opsi_db = {
    "charset": "utf8mb4",
    "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
}
if env_bool("DB_SSL"):
    # DB_SSL=1 + DB_SSL_CA=/path/ke/ca.pem untuk MySQL terkelola yang mewajibkan TLS.
    _ca = env("DB_SSL_CA")
    _opsi_db["ssl"] = {"ca": _ca} if _ca else {}


def _database_dari_url(url: str) -> dict:
    """Ubah DATABASE_URL/MYSQL_URL (mysql://user:pass@host:3306/nama) menjadi konfigurasi Django."""
    parsed = urlparse(url)
    if parsed.scheme not in {"mysql", "mysql+pymysql", "mysql+mysqldb"}:
        raise ImproperlyConfigured(
            "DATABASE_URL/MYSQL_URL harus memakai skema mysql:// atau mysql+pymysql://, "
            f"bukan {parsed.scheme!r}."
        )
    if not parsed.hostname or not parsed.path.strip("/"):
        raise ImproperlyConfigured("DATABASE_URL/MYSQL_URL wajib memuat host dan nama database.")
    return {
        "ENGINE": "django.db.backends.mysql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname,
        "PORT": str(parsed.port or 3306),
        "OPTIONS": _opsi_db,
        "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "0")),
    }


DATABASE_URL = env("DATABASE_URL") or env("MYSQL_URL")
if DATABASE_URL:
    DATABASES = {"default": _database_dari_url(DATABASE_URL)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("DB_NAME", "siakad"),
            "USER": env("DB_USER", "root"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": _opsi_db,
            # Serverless: jangan menahan koneksi terlalu lama.
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "0")),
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

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Vercel: folder proyek read-only. Tanpa storage eksternal, unggahan hanya bisa ditulis
# sementara ke /tmp (hilang saat instance didaur ulang).
if ON_VERCEL and not env("AWS_STORAGE_BUCKET_NAME"):
    MEDIA_ROOT = Path("/tmp/siakad-media")

# Opsional: unggahan disimpan ke S3-compatible storage (AWS S3, Cloudflare R2,
# Supabase Storage, MinIO, dll). Aktif bila AWS_STORAGE_BUCKET_NAME diisi.
if env("AWS_STORAGE_BUCKET_NAME"):
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": env("AWS_STORAGE_BUCKET_NAME"),
                "region_name": env("AWS_S3_REGION_NAME", "us-east-1"),
                "endpoint_url": env("AWS_S3_ENDPOINT_URL") or None,
                "custom_domain": env("AWS_S3_CUSTOM_DOMAIN") or None,
                "querystring_auth": env_bool("AWS_QUERYSTRING_AUTH", True),
                "file_overwrite": env_bool("AWS_S3_FILE_OVERWRITE", False),
            },
        },
        # File statis tetap dikumpulkan ke STATIC_ROOT dan dilayani CDN Vercel.
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Email: semua email ditangkap Mailpit di lokal (lihat .env.example).
# Di Vercel tidak ada Mailpit; default ke console agar OTP/pengingat tampil di log fungsi
# dan tidak menggagalkan request karena mencoba SMTP 127.0.0.1.
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if ON_VERCEL
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = env("EMAIL_HOST", "127.0.0.1")
EMAIL_PORT = int(env("EMAIL_PORT", "1025"))
EMAIL_USE_TLS = False
# Pengaman: semua akun kini aktif, sehingga pengingat tugas dikirim ke SEMUA mahasiswa. Alamatnya memakai
# domain asli kampus (NPM@student.upnjatim.ac.id), jadi SMTP selain Mailpit lokal ditolak sejak awal.
if EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend" and EMAIL_HOST not in {"127.0.0.1", "localhost", "::1"}:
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
