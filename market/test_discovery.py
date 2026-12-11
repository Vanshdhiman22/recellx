from datetime import timedelta
import hashlib, hmac, json
from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.utils import timezone
from .models import Device, StoreLead, Subscription
from .services import eligible
from .reservation import send_confirmation

class DiscoveryFlow(TestCase):
    def setUp(self):
        self.phone=Device.objects.get(pk="AR-101")
        self.path="/store/request/reservation/?unit="+self.phone.pk

    def data(self,client):
        client.get(self.path)
        return {"form_key":client.session["lead_form_key"],"name":"Test visitor","whatsapp":"+919000000000",
                "visit_date":timezone.localdate()+timedelta(days=1),"slot":"morning","consent":"on"}

    def test_exclusive_hold_and_simulated_confirmation(self):
        other=Client()
        first,second=self.data(self.client),self.data(other)
        self.assertRedirects(self.client.post(self.path,first),"/store/receipt/")
        self.assertContains(other.post(self.path,second),"already been reserved")
        lead=StoreLead.objects.get()
        self.assertEqual(lead.token_amount,500)
        send_confirmation()
        lead.refresh_from_db()
        self.assertEqual(lead.confirmation,"simulated")

    @override_settings(RESERVATION_TERMS="Approved terms for this test.")
    @patch.dict("os.environ",{"RESERVATION_PAYMENTS":"live","RAZORPAY_KEY_ID":"test","RAZORPAY_KEY_SECRET":"test","RAZORPAY_WEBHOOK_SECRET":"secret"})
    def test_signed_confirmation_is_idempotent(self):
        until=timezone.now()+timedelta(minutes=20)
        Device.objects.filter(pk=self.phone.pk).update(state="reserved",hold_until=until)
        lead=StoreLead.objects.create(device=self.phone,kind="reservation",payment_state="pending",token_amount=500,hold_expires=until,payment_link="link")
        event={"event":"payment_link.paid","payload":{"payment_link":{"entity":{"id":"link","reference_id":str(lead.pk)}},"payment":{"entity":{"id":"test-payment","amount":50000,"currency":"INR","status":"captured"}}}}
        raw=json.dumps(event).encode()
        url="/payments/reservation/webhook/"
        self.assertEqual(self.client.post(url,raw,content_type="application/json").status_code,403)
        sig=hmac.new(b"secret",raw,hashlib.sha256).hexdigest()
        for i in range(2):
            self.assertEqual(self.client.post(url,raw,content_type="application/json",HTTP_X_RAZORPAY_SIGNATURE=sig).status_code,200)
        lead.refresh_from_db()
        self.assertEqual(lead.payment_state,"paid")
        self.assertEqual(lead.confirmation,"queued")

    def test_matching_and_category_filters(self):
        sub=Subscription(name="Visitor",email="test@example.test",consent=True,storage_wanted="1 TB")
        self.assertFalse(eligible(self.phone,sub))
        sub.storage_wanted=self.phone.storage
        sub.grade_wanted=self.phone.grade
        self.assertTrue(eligible(self.phone,sub))
        self.assertContains(self.client.get("/buy/?category=open"),"DEMO-IP17E-SOFT-PINK-256")
        self.assertContains(self.client.get("/buy/?compare="+self.phone.pk),"Your comparison")
        self.assertContains(self.client.get("/sell?upgrade="+self.phone.pk),self.phone.model)
