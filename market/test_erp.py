from django.contrib.auth.models import User
from django.test import TestCase
from .models import Device, Favourite, Order, PaymentReceipt, Subscription


class StoreOperations(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser("test-owner","owner@example.test","test-only")
        self.buyer=User.objects.create_user("buyer",email="buyer@example.test")
        self.order=Order.objects.create(user=self.buyer,total=10000,fingerprint="test")
        self.client.force_login(self.owner)

    def test_partial_final_and_duplicate_receipts(self):
        url="/admin/owner/payments/"
        data={"order":self.order.pk,"amount":3000,"method":"upi","reference":"receipt-a"}
        self.assertEqual(self.client.post(url,data).status_code,302)
        self.assertContains(self.client.post(url,data),"already recorded")
        self.assertContains(self.client.post(url,{**data,"amount":8000,"reference":"receipt-b"}),"outstanding balance")
        self.assertEqual(self.client.post(url,{**data,"amount":7000,"reference":"receipt-b"}).status_code,302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment,"received")
        self.assertEqual(list(PaymentReceipt.objects.values_list("recorded_by_id",flat=True)),[self.owner.pk]*2)

    def test_interest_and_privacy(self):
        Subscription.objects.create(user=self.buyer,email=self.buyer.email,name="Buyer",consent=True,email_alerts=True)
        Favourite.objects.create(user=self.buyer,device=Device.objects.get(pk="AR-101"))
        url="/admin/owner/customers/"
        self.assertContains(self.client.get(url),"Both signals")
        self.assertContains(self.client.get(url),self.buyer.email)
        self.client.force_login(self.buyer)
        for path in [url,"/admin/owner/payments/"]:
            response=self.client.get(path)
            self.assertEqual(response.status_code,302)
            self.assertNotIn(self.buyer.email.encode(),response.content)
