"""Independent loopback-only training desk. Its database and uploads are private to this sandbox."""
import os
from pathlib import Path

root = Path(__file__).resolve().parent
state = root / ".owner-training"
state.mkdir(exist_ok=True)
for key in ("DATABASE_URL", "SUPABASE_S3_ENDPOINT", "PUBLIC_HOST", "APERTURE_SECRET"):
    os.environ.pop(key, None)
os.environ.update(DJANGO_SETTINGS_MODULE="market.settings", APERTURE_STATE_DIR=str(state),
                  APERTURE_TRADE_DB=str(state / "trade.sqlite3"), APERTURE_ALERT_MODE="demo",
                  APERTURE_PUBLIC_ORIGIN="http://127.0.0.1:8874")
from django.conf import settings
settings.MEDIA_ROOT = state / "uploads"
settings.SESSION_COOKIE_NAME = "recellx_training_session"
settings.CSRF_COOKIE_NAME = "recellx_training_csrf"
settings.OWNER_LAYOUT_PREVIEW = False
settings.MIDDLEWARE = [*settings.MIDDLEWARE, "market.training.TrainingOperator"]
from django.core.wsgi import get_wsgi_application
app = get_wsgi_application()
from django.core.management import call_command
from market.training import seed
from waitress import serve
from threading import Thread
call_command("migrate", interactive=False, verbosity=0)
seed()
Thread(target=call_command, args=("stockworker",), daemon=True).start()
serve(app,host="127.0.0.1",port=8874)
