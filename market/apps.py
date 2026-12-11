from django.apps import AppConfig
class MarketConfig(AppConfig):
    name="market"
    verbose_name="ReCellx"
    def ready(self):
        from django.db import transaction
        from django.db.models.signals import post_save
        from .models import StockEvent
        from .services import match_events
        def enqueue(sender,created,**kwargs):
            if created:transaction.on_commit(match_events)
        post_save.connect(enqueue,sender=StockEvent,weak=False,dispatch_uid="process-stock-event")

