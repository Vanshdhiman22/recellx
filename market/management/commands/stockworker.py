import time
from django.conf import settings
from django.core.management.base import BaseCommand,CommandError
from django.db import close_old_connections,OperationalError
from market.alerts import sweep

class Command(BaseCommand):
    help="Process stock alerts using the explicitly selected delivery mode."
    def add_arguments(self,parser):
        parser.add_argument("--once",action="store_true")
    def handle(self,*args,**opts):
        if settings.ALERT_MODE not in ("demo","live"):raise CommandError("ALERT_MODE must be demo or live.")
        while True:
            close_old_connections()
            try:sweep()
            except OperationalError:
                if opts["once"]:raise
                self.stderr.write("Database unavailable; retrying.")
            if opts["once"]:return
            time.sleep(5)

