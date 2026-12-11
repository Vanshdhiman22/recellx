import os
import sqlite3
from pathlib import Path
os.environ.setdefault("DJANGO_SETTINGS_MODULE","market.settings")
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from waitress import serve
def run():
    application=get_wsgi_application()
    call_command("migrate",interactive=False,verbosity=0)
    with sqlite3.connect(os.getenv("APERTURE_TRADE_DB",str(Path(__file__).parent/"store.sqlite3"))) as db:
        db.execute("CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, receipt TEXT NOT NULL)")
    serve(application,host=os.getenv("APERTURE_BIND","127.0.0.1"),port=int(os.getenv("APERTURE_PORT","8764")),threads=8)
if __name__=="__main__":run()

