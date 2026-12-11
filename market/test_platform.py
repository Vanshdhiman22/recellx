import uuid
from datetime import timedelta
from django.test import TestCase,Client
from django.contrib.auth.models import User
from django.utils import timezone
from .models import Device,Delivery,Subscription,Order,OrderNotice,StoreSettings
from .services import reserve_cart,checkout,Unavailable,expire_holds
from .alerts import sweep

class PlatformJourney(TestCase):
    def test_guest_publication_to_purchase(self):
        fields=dict(name="Guest",email="guest@example.test",brands="Apple",minimum=0,maximum=100000,consent="on",email_alerts="on")
        self.assertEqual(self.client.get("/preferences/").status_code,200)
        saved=self.client.post("/preferences/",fields)
        guest=Subscription.objects.get(email=fields["email"])
        self.assertIsNone(guest.user_id)
        self.assertEqual(saved.url,f"/preferences/{guest.token}/")
        self.assertNotContains(Client().get("/preferences/"),guest.email)
        customer=User.objects.create_user("buyer",email="buyer@example.test")
        p=Device.objects.get(pk="DEMO-7");p.state="available"
        with self.captureOnCommitCallbacks(execute=True):p.save()
        self.assertEqual(Delivery.objects.filter(subscriber=guest).count(),1)
        sweep();alert=Delivery.objects.get();self.assertEqual(alert.status,"simulated")
        self.assertIn("ref=",alert.payload["url"]);self.assertEqual(alert.payload["storage"],p.storage);self.assertEqual(alert.payload["warranty"],p.warranty)
        # A second publication enqueues pending work. Checkout cancels it immediately.
        p.state="reserved";p.save();p.state="available"
        with self.captureOnCommitCallbacks(execute=True):p.save()
        order=checkout(customer,uuid.uuid4(),[dict(unit=p.pk,kit=False,warranty=False)],email_updates=True)
        self.assertFalse(Delivery.objects.filter(status="queued").exists())
        sweep();self.assertEqual(order.notices.get().dispatch,"simulated")
        order.payment="received";order.status="Dispatched";order.save();sweep()
        self.assertEqual(set(order.notices.values_list("status",flat=True)),{"Confirmed","Payment confirmed","Dispatched"})
        self.client.post(f"/unsubscribe/{guest.token}/")
        guest.refresh_from_db();self.assertFalse(guest.consent)
        self.assertFalse(Delivery.objects.filter(status="delivered").exists())
    def test_owner_bound_hold_and_expiry(self):
        a,b=User.objects.create_user("a"),User.objects.create_user("b")
        p=Device.objects.get(pk="AR-101");items=[dict(unit=p.pk,kit=False,warranty=False)]
        reserve_cart(a,[p.pk]);p.refresh_from_db();self.assertEqual(p.state,"reserved")
        with self.assertRaises(Unavailable):reserve_cart(b,[p.pk])
        with self.assertRaises(Unavailable):checkout(b,uuid.uuid4(),items)
        Device.objects.filter(pk=p.pk).update(hold_until=timezone.now()-timedelta(seconds=1));expire_holds()
        reserve_cart(b,[p.pk]);checkout(b,uuid.uuid4(),items)
        p.refresh_from_db();self.assertEqual(p.state,"sold");self.assertIsNone(p.reserved_by)
    def test_frequency_and_channel_controls(self):
        guest=Subscription.objects.create(name="Guest",email="test@example.test",minimum=0,maximum=200000,consent=True,email_alerts=True)
        cfg=StoreSettings.objects.get();cfg.max_daily_alerts=1;cfg.save()
        for unit in ("AR-101","AR-102"):
            p=Device.objects.get(pk=unit);p.state="reserved";p.save();p.state="available"
            with self.captureOnCommitCallbacks(execute=True):p.save()
        sweep();self.assertEqual(guest.deliveries.filter(status="simulated").count(),1)
        self.assertEqual(guest.deliveries.filter(status="retry").count(),1)
        cfg.email_enabled=False;cfg.save()
        guest.deliveries.filter(status="retry").update(next_attempt=timezone.now())
        sweep();self.assertEqual(guest.deliveries.filter(status="blocked").count(),1)

