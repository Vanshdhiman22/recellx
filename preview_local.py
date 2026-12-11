"""Start an isolated demo on loopback. Run with --restricted to preview paused enrollment."""
import argparse
import os
import sqlite3
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--restricted", action="store_true")
args = parser.parse_args()
root = Path(__file__).resolve().parent
state = root / (".restricted-state" if args.restricted else ".runtime")
state.mkdir(exist_ok=True)
for key in ("DATABASE_URL", "PUBLIC_HOST", "SUPABASE_S3_ENDPOINT", "APERTURE_SECRET"):
    os.environ.pop(key, None)
os.environ.update(DJANGO_SETTINGS_MODULE="market.settings", APERTURE_STATE_DIR=str(state),
                  APERTURE_TRADE_DB=str(state / "trade.sqlite3"), APERTURE_ALERT_MODE="demo")
from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from waitress import serve

settings.PUBLIC_DEMO = args.restricted
app = get_wsgi_application()
call_command("migrate", interactive=False, verbosity=0)
with sqlite3.connect(os.environ["APERTURE_TRADE_DB"]) as db:
    db.execute("CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, receipt TEXT NOT NULL)")
serve(app, host="127.0.0.1", port=8872 if args.restricted else 8871)
