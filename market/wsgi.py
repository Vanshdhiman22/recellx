import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "market.settings")
from django.conf import settings
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
if os.getenv("VERCEL") and settings.PUBLIC_DEMO:
    # Seed this demo instance from the project's migrations, never from local customer records.
    from django.core.management import call_command
    from pathlib import Path
    import fcntl
    with (settings.STATE / "init.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        marker = settings.STATE / "ready-v18"
        if not marker.exists():
            call_command("migrate", interactive=False, verbosity=0)
            marker.touch()
