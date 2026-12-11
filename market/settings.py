import os
import secrets
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("APERTURE_STATE_DIR", "/tmp/recellx" if os.getenv("VERCEL") else BASE_DIR / ".runtime"))
STATE.mkdir(exist_ok=True)
key = STATE / "secret"
if not key.exists():
    try:
        with key.open("x") as f:
            f.write(secrets.token_hex(48))
    except FileExistsError:
        pass
SECRET_KEY = os.environ.get("APERTURE_SECRET") or key.read_text()
DEBUG = False
ALLOWED_HOSTS = ["localhost","127.0.0.1"]
ROOT_URLCONF = "market.urls"
INSTALLED_APPS = ["django.contrib.admin","django.contrib.auth","django.contrib.contenttypes","django.contrib.sessions","django.contrib.messages","django.contrib.staticfiles","market"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware","django.contrib.sessions.middleware.SessionMiddleware","django.middleware.common.CommonMiddleware","django.middleware.csrf.CsrfViewMiddleware","django.contrib.auth.middleware.AuthenticationMiddleware","django.contrib.messages.middleware.MessageMiddleware","django.middleware.clickjacking.XFrameOptionsMiddleware"]
TEMPLATES = [{"BACKEND":"django.template.backends.django.DjangoTemplates","DIRS":[BASE_DIR/"templates"],"APP_DIRS":True,"OPTIONS":{"context_processors":["django.template.context_processors.request","django.contrib.auth.context_processors.auth","django.contrib.messages.context_processors.messages"]}}]
DATABASES = {"default":{"ENGINE":"django.db.backends.sqlite3","NAME":STATE/"market.sqlite3","OPTIONS":{"transaction_mode":"IMMEDIATE","timeout":20}}}
AUTH_PASSWORD_VALIDATORS = [{"NAME":"django.contrib.auth.password_validation."+v} for v in ["UserAttributeSimilarityValidator","MinimumLengthValidator","CommonPasswordValidator","NumericPasswordValidator"]]
LOGIN_URL="/login/"
LOGIN_REDIRECT_URL="/account/"
LOGOUT_REDIRECT_URL="/"
STATIC_URL="/static/"
MEDIA_URL="/uploads/"
MEDIA_ROOT=BASE_DIR/"uploads"
DEFAULT_AUTO_FIELD="django.db.models.BigAutoField"
TIME_ZONE="Asia/Kolkata"
USE_TZ=True
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE="Lax"
SECURE_CONTENT_TYPE_NOSNIFF=True
DATA_UPLOAD_MAX_MEMORY_SIZE=1000000

DATABASES["default"]["TEST"]={"NAME":STATE/"verification.sqlite3"}

ALERT_MODE=os.environ.get("APERTURE_ALERT_MODE","demo")
ALERT_ORIGIN=os.environ.get("APERTURE_PUBLIC_ORIGIN","http://127.0.0.1:8764").rstrip("/")
PUBLIC_DEMO = False

# Optional public deployment. The local service remains independent of cloud providers.
if os.getenv("DATABASE_URL"):
    import dj_database_url
    DATABASES["default"]=dj_database_url.parse(os.environ["DATABASE_URL"],conn_max_age=60)
if os.getenv("SUPABASE_S3_ENDPOINT"):
    STORAGES={
      "default":{"BACKEND":"storages.backends.s3.S3Storage","OPTIONS":{
        "endpoint_url":os.environ["SUPABASE_S3_ENDPOINT"],"bucket_name":os.environ["SUPABASE_STORAGE_BUCKET"],
        "access_key":os.environ["SUPABASE_S3_ACCESS_KEY"],"secret_key":os.environ["SUPABASE_S3_SECRET_KEY"],
        "region_name":os.environ["SUPABASE_REGION"],"custom_domain":os.environ["PRODUCT_MEDIA_HOST"],
        "querystring_auth":False,"file_overwrite":False}},
      "staticfiles":{"BACKEND":"django.contrib.staticfiles.storage.StaticFilesStorage"}}
if os.getenv("PUBLIC_HOST"):
    ALLOWED_HOSTS=[os.environ["PUBLIC_HOST"]]
    CSRF_TRUSTED_ORIGINS=["https://"+os.environ["PUBLIC_HOST"]]
    SESSION_COOKIE_SECURE=CSRF_COOKIE_SECURE=True
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO","https")

OWNER_LAYOUT_PREVIEW = os.getenv("RECELLX_OWNER_LAYOUT_PREVIEW") == "1"

WSGI_APPLICATION = "market.wsgi.application"
if os.getenv("VERCEL"):
    ALLOWED_HOSTS = [".vercel.app"] + ([os.environ["PUBLIC_HOST"]] if os.getenv("PUBLIC_HOST") else [])
    STATIC_ROOT = BASE_DIR / "staticfiles"
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    OWNER_LAYOUT_PREVIEW = False
    PUBLIC_DEMO = not os.getenv("DATABASE_URL")
    if PUBLIC_DEMO:
        MIDDLEWARE.insert(0, "market.cloud_demo.DemoBoundary")

RESERVATION_TOKEN=int(os.getenv("RESERVATION_TOKEN_INR","500"))
RESERVATION_MINUTES=int(os.getenv("RESERVATION_MINUTES","20"))
RESERVATION_TERMS=os.getenv("RESERVATION_TERMS","")
