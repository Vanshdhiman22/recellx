import base64
import hashlib
import hmac
import json
import time
from datetime import timedelta
from unittest.mock import patch,Mock
from django.contrib.auth.models import User
from django.test import Client,TestCase,override_settings
from django.utils import timezone
from .alerts import process_one,sweep,TransportFailure,live_transport
from .models import Device,Photo,Subscription,Delivery,AlertWorker
from .services import match_events

class StockAutomation(TestCase):
    def setUp(self):
        self.person=User.objects.create_user("subscriber")
        self.sub=Subscription.objects.create(user=self.person,name="Test subscriber",email="subscriber@example.test",whatsapp="+919999999999",brands="Apple",minimum=100,maximum=60000,consent=True,email_alerts=True,whatsapp_alerts=True,push_alerts=True)
    def publish(self):
        p=Device.objects.get(pk="AR-101")
        p.pk="QA-STOCK";p.published=False;p.save(force_insert=True)
        Photo.objects.create(device=p,demo_asset="AR-101.webp",caption="Illustration")
        p.published=True
        with self.captureOnCommitCallbacks(execute=True):p.save()
        return p
    def test_publish_to_demo_worker_dedup_and_owner_ui(self):
        self.publish()
        with patch("market.alerts.live_transport",side_effect=AssertionError("unexpected external send")):
            sweep();match_events();sweep()
        self.assertEqual(Delivery.objects.filter(status="simulated",delivered_at=None,attempts=1).count(),3)
        job=Delivery.objects.first();self.assertIn("/phones/QA-STOCK/",job.payload["url"]);self.assertTrue(job.payload["image"])
        self.assertEqual(self.client.get("/admin/automation/").status_code,302)
        self.client.force_login(self.person)
        self.assertEqual(self.client.post("/admin/automation/",{"action":"pause"}).status_code,302)
        owner=User.objects.create_superuser("owner","owner@example.test","test-pass")
        self.client.force_login(owner)
        self.assertContains(self.client.get("/admin/"),"/admin/automation/")
        self.assertContains(self.client.get("/admin/automation/"),"simulated")
        self.client.post("/admin/automation/",{"action":"pause"})
        self.assertTrue(AlertWorker.objects.get().paused)
        self.client.post("/admin/automation/",{"action":"resume"})
        self.assertFalse(AlertWorker.objects.get().paused)
    def test_stale_stock_and_preference_changes(self):
        p=self.publish();p.state="reserved";p.save();sweep()
        self.assertEqual(Delivery.objects.filter(status="cancelled").count(),3)
        p.state="available"
        with self.captureOnCommitCallbacks(execute=True):p.save()
        self.sub.minimum=59999;self.sub.save();sweep()
        self.assertEqual(Delivery.objects.filter(status="cancelled").count(),6)
        self.sub.minimum=100;self.sub.save()
        p.state="reserved";p.save();p.state="available"
        with self.captureOnCommitCallbacks(execute=True):p.save()
        self.client.post("/unsubscribe/"+str(self.sub.token)+"/");sweep()
        self.assertEqual(Delivery.objects.filter(status="cancelled").count(),9)
    @override_settings(ALERT_MODE="live")
    def test_retry_and_ambiguous_outcome(self):
        self.publish();jobs=Delivery.objects.all()
        def limited(job,data):raise TransportFailure("retry","Rate limit")
        self.assertTrue(process_one(limited))
        retry=jobs.get(status="retry");self.assertGreater(retry.next_attempt,timezone.now())
        jobs.exclude(pk=retry.pk).update(status="cancelled")
        jobs.filter(pk=retry.pk).update(next_attempt=timezone.now())
        process_one(lambda job,data:"local-test-id")
        retry.refresh_from_db();self.assertEqual((retry.status,retry.attempts,retry.delivered_at),("accepted",2,None))
        jobs.filter(pk=retry.pk).update(status="processing",claimed_at=timezone.now()-timedelta(minutes=6))
        sweep();retry.refresh_from_db();self.assertEqual(retry.status,"review")
        self.assertFalse(process_one(lambda *args:self.fail("Unexpected replay")))
    @override_settings(ALERT_MODE="live")
    def test_live_jobs_are_never_simulated(self):
        self.publish()
        with override_settings(ALERT_MODE="demo"):sweep()
        self.assertEqual(Delivery.objects.filter(status="queued",mode="live").count(),3)
        with patch("market.alerts.missing",return_value=["missing"]),patch("market.alerts.live_transport",side_effect=AssertionError()):
            sweep()
        self.assertEqual(Delivery.objects.filter(status="blocked").count(),3)
    @override_settings(ALERT_MODE="live",ALERT_ORIGIN="https://example.test")
    def test_provider_adapters_and_signed_receipts(self):
        self.publish()
        keys={"ALERT_RESEND_KEY":"test","ALERT_EMAIL_FROM":"store@example.test","ALERT_META_TOKEN":"test","ALERT_META_PHONE_ID":"123","ALERT_META_VERSION":"v27.0","ALERT_META_TEMPLATE":"stock_alert","ALERT_META_LANGUAGE":"en","ALERT_VAPID_SUBJECT":"mailto:store@example.test","ALERT_VAPID_PUBLIC":"test","ALERT_VAPID_PRIVATE":"test","ALERT_META_APP_SECRET":"test-secret","ALERT_RESEND_WEBHOOK_SECRET":"whsec_"+base64.b64encode(b"test-secret").decode()}
        self.client.force_login(self.person)
        def key(b):return base64.urlsafe_b64encode(b).decode().rstrip("=")
        info={"endpoint":"https://fcm.googleapis.com/fcm/send/test","keys":{"auth":key(b"x"*16),"p256dh":key(b"\x04"+b"x"*64)}}
        self.assertEqual(self.client.post("/api/push-enrollment/",info,content_type="application/json").status_code,200)
        self.assertEqual(self.client.post("/api/push-enrollment/",{**info,"endpoint":"http://127.0.0.1/private"},content_type="application/json").status_code,400)
        def fake_post(url,**opts):
            self.assertFalse(opts["allow_redirects"])
            payload=opts["json"]
            if "resend" in url:
                self.assertIn("QA-STOCK",payload["html"])
                return Mock(status_code=200,json=lambda:{"id":"email-1"})
            self.assertEqual(payload["type"],"template")
            self.assertEqual(payload["template"]["components"][0]["parameters"][0]["type"],"image")
            return Mock(status_code=200,json=lambda:{"messages":[{"id":"wa-1"}]})
        with patch.dict("os.environ",keys),patch("market.alerts.requests.post",side_effect=fake_post),patch("market.alerts.subprocess.run",return_value=Mock(stdout='{"status":201}')) as push:
            sweep()
            self.assertEqual(Delivery.objects.filter(status="accepted").count(),3);push.assert_called_once()
            payload=json.dumps({"entry":[{"changes":[{"value":{"metadata":{"phone_number_id":"123"},"statuses":[{"id":"wa-1","status":"delivered"}]}}]}]}).encode()
            sig=hmac.new(b"test-secret",payload,hashlib.sha256).hexdigest()
            self.assertEqual(self.client.post("/integrations/meta/status/",payload,content_type="application/json").status_code,403)
            self.assertEqual(self.client.post("/integrations/meta/status/",payload,content_type="application/json",HTTP_X_HUB_SIGNATURE_256="sha256="+sig).status_code,200)
            stamp=str(int(time.time()));body=b'{"type":"email.delivered","data":{"email_id":"email-1"}}'
            sig=base64.b64encode(hmac.new(b"test-secret",b"msg."+stamp.encode()+b"."+body,hashlib.sha256).digest()).decode()
            self.assertEqual(self.client.post("/integrations/email/status/",body,content_type="application/json",HTTP_SVIX_ID="msg",HTTP_SVIX_TIMESTAMP=stamp,HTTP_SVIX_SIGNATURE="v1,"+sig).status_code,200)
            self.assertEqual(Delivery.objects.filter(status="delivered").count(),2)


class OwnerNotifications(TestCase):
    def test_owner_click_releases_one_arrival_once(self):
        from django.contrib.auth import get_user_model
        from .models import StockEvent
        from .services import match_events

        owner = get_user_model().objects.create_superuser("desk-owner", "owner@example.test", "test-only")
        phone = Device.objects.get(pk="AR-101")
        phone.pk = "DESK-CLICK"
        phone._owner_added_stock = True
        phone.save(force_insert=True)
        event = StockEvent.objects.get(device=phone)
        allowed = Subscription.objects.create(name="Buyer", email="buyer@example.test", consent=True,
                                                brands=phone.brand, email_alerts=True)
        Subscription.objects.create(name="Opted out", email="off@example.test", consent=False)
        Subscription.objects.create(name="Other brand", email="other@example.test", consent=True, brands="Other")
        match_events()
        self.assertFalse(Delivery.objects.filter(event=event).exists())
        desk = "/admin/owner/?q=DESK-CLICK"
        url = "/admin/owner/DESK-CLICK/notify/"
        self.assertEqual(self.client.post(url, {"event": event.pk}).status_code, 302)
        self.client.force_login(owner)
        self.assertContains(self.client.get(desk), "1 matching subscriber")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url, {"event": event.pk})
        self.client.post(url, {"event": event.pk})
        self.assertEqual(list(Delivery.objects.filter(event=event).values_list("subscriber_id", flat=True)), [allowed.pk])
        with patch("market.alerts.live_transport", side_effect=AssertionError("Unexpected live send")):
            sweep()
        self.assertEqual(Delivery.objects.get(event=event).status, "simulated")
        self.assertContains(self.client.get(desk), "Announcement queued")
