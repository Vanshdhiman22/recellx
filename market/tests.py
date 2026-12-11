import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections,transaction
from django.test import Client,TestCase,TransactionTestCase,override_settings
from .models import Device,Order,OrderLine,Favourite,Subscription,Delivery,Photo,StoreSettings
from .services import checkout,Unavailable,match_events

class Shopping(TestCase):
    def setUp(self):
        self.user=User.objects.create_user("customer",password=uuid.uuid4().hex)
        self.owner=User.objects.create_superuser("owner","owner@example.test",uuid.uuid4().hex)
        self.c=Client()
        self.phone=Device.objects.get(pk="AR-101")

    @override_settings(PUBLIC_DEMO=True)
    def test_public_demo_account_keeps_orders_private(self):
        self.c.post("/cart/add/AR-101/")
        self.assertContains(self.c.get("/account/", follow=True), "Continue with demo account")
        self.assertRedirects(self.c.post("/login/", {"next": "/cart/"}), "/cart/")
        self.assertContains(self.c.get("/cart/"), "Place demo order")
        key = self.c.session["checkout_key"]
        self.c.post("/checkout/", {"key": key, "email_updates": "on"})
        order = Order.objects.get(pk=key)
        self.assertFalse(order.user.has_usable_password())
        self.assertEqual(order.user.email, "")
        self.assertFalse(order.email_updates)
        self.assertContains(self.c.get("/account/"), key)
        another_visitor = Client()
        self.assertRedirects(another_visitor.post("/login/"), "/account/")
        self.assertNotContains(another_visitor.get("/account/"), key)

    def test_auth_boundaries_and_owner_management(self):
        self.assertEqual(self.c.get("/admin/market/device/").status_code,302)
        self.c.force_login(self.user)
        self.assertEqual(self.c.get("/admin/market/device/").status_code,302)
        strict=Client(enforce_csrf_checks=True);strict.force_login(self.user)
        self.assertEqual(strict.post("/favourite/AR-101/").status_code,403)
        self.c.force_login(self.owner)
        for route in ("market/device","market/order","auth/user","market/subscription","market/storesettings","market/review"):
            self.assertEqual(self.c.get("/admin/"+route+"/").status_code,200)
        phone=self.phone
        image=io.BytesIO();Image.new("RGB",(32,32),"blue").save(image,"PNG")
        fields={k:getattr(phone,k) for k in ("brand","model","ram","storage","colour","original_price","price","battery","grade","age_months","warranty","accessories","repairs","wear")}
        data={**fields,"condition":"second-hand","unit":"TEST-UPLOAD","published":"on","demo":"on","state":"available","photos-TOTAL_FORMS":"2","photos-INITIAL_FORMS":"0","photos-MIN_NUM_FORMS":"0","photos-MAX_NUM_FORMS":"1000","_save":"Save"}
        for i in range(2):
            data[f"photos-{i}-image"]=SimpleUploadedFile(f"photo{i}.png",image.getvalue(),content_type="image/png")
            data[f"photos-{i}-caption"]=f"View {i+1}"
            data[f"photos-{i}-angle"]=("front", "wear")[i]
        import tempfile
        from django.test import override_settings
        with tempfile.TemporaryDirectory() as tmp,override_settings(MEDIA_ROOT=tmp):
            result=self.c.post("/admin/market/device/add/",data)
            self.assertEqual(result.status_code,302, (result.context["adminform"].form.errors, [f.formset.errors for f in result.context["inline_admin_formsets"]]) if result.status_code==200 else "")
            new=Device.objects.get(pk="TEST-UPLOAD");self.assertEqual(new.photos.count(),2)
            self.assertTrue(new.cover.endswith(".webp"))
            new.demo = False
            new.save(update_fields=["demo"])
            Photo.objects.create(device=new, demo_asset="AR-101.webp", caption="Illustration only")
            inspection = self.c.get("/phones/TEST-UPLOAD/")
            self.assertContains(inspection, "Photos of this unit")
            self.assertContains(inspection, new.cover)
            self.assertContains(inspection, "View 1")
            self.assertContains(inspection, "Wear · View 2")
            self.assertContains(inspection, "Unit photos awaiting upload: back.")
            self.assertNotContains(inspection, "Illustration only")

            self.assertContains(self.c.get("/phones/TEST-UPLOAD/"),"View 2")
            new.state="reserved";new.save()
            self.assertContains(self.c.get("/phones/TEST-UPLOAD/"),"Reserved")
            self.assertEqual(self.c.post("/admin/market/device/TEST-UPLOAD/delete/",{"post":"yes"}).status_code,302)
        for path,action,pk in [("market/device","inventory_csv","AR-101"),("auth/user","customer_csv",self.user.pk)]:
            response=self.c.post("/admin/"+path+"/",{"action":action,"_selected_action":[pk],"index":0})
            self.assertIn("text/csv",response["Content-Type"])

    def test_owner_updated_price_tracking_and_support(self):
        self.c.force_login(self.owner)
        cfg=StoreSettings.objects.get()
        self.assertEqual(self.c.post(f"/admin/market/storesettings/{cfg.pk}/change/",{"max_daily_alerts":6,"email_heading":"Fresh stock","banner":"Test arrival banner","support_number":"919999999999","_save":"Save"}).status_code,302)
        self.assertContains(self.c.get("/"),"Test arrival banner")
        self.assertContains(self.c.get("/phones/AR-101/"),"https://wa.me/919999999999")
        self.c.force_login(self.user)
        self.c.post("/cart/add/AR-101/");self.c.get("/cart/");key=self.c.session["checkout_key"]
        self.phone.price+=100;self.phone.save()
        self.c.post("/checkout/",{"key":key});self.assertFalse(Order.objects.exists())
        self.c.get("/cart/");self.c.post("/checkout/",{"key":key});order=Order.objects.get()
        self.c.force_login(self.owner)
        self.assertEqual(self.c.post(f"/admin/market/order/{order.pk}/change/",{"payment":"none","status":"Dispatched","lines-TOTAL_FORMS":"1","lines-INITIAL_FORMS":"1","lines-MIN_NUM_FORMS":"0","lines-MAX_NUM_FORMS":"0","lines-0-id":order.lines.get().pk,"_save":"Save"}).status_code,302)
        self.c.force_login(self.user);self.assertContains(self.c.get("/account/"),"Dispatched")

    def test_account_and_order(self):
        new=self.c.post("/register/",dict(username="shopper",first_name="Demo",email="shopper@example.test",password1="Sample-Test-Passphrase-729",password2="Sample-Test-Passphrase-729"))
        self.assertEqual(new.status_code,302)
        self.c.post("/favourite/AR-101/")
        self.assertContains(self.c.get("/account/"),"AR-101")
        self.c.post("/account/",dict(first_name="Updated",last_name="Buyer",email="buyer@example.test"))
        self.c.post("/cart/add/AR-101/",{"kit":"on","warranty":"on"})
        self.c.get("/cart/")
        key=self.c.session["checkout_key"]
        self.c.post("/checkout/",{"key":key});self.c.post("/checkout/",{"key":key})
        self.assertEqual(Order.objects.count(),1);self.assertEqual(OrderLine.objects.count(),1)
        self.assertEqual(Order.objects.get().total,56398)
        self.phone.refresh_from_db();self.assertEqual(self.phone.state,"sold")
        self.assertContains(self.c.get("/account/"),"Confirmed")
        self.c.force_login(self.user);self.assertNotContains(self.c.get("/account/"),key)
        self.assertEqual(self.c.get("/api/availability").json()["AR-101"][0],"sold")
        self.assertContains(self.c.get("/catalog/second-hand/?state=sold"),"iPhone 17")

    def test_preferences_outbox(self):
        self.c.force_login(self.user)
        fields=dict(name="Demo",email="buyer@example.test",whatsapp="+919999999999",brands="Samsung",models_wanted="Example fold",minimum=5000,maximum=60000,consent="on",email_alerts="on",whatsapp_alerts="on",push_alerts="on")
        self.assertEqual(self.c.post("/preferences/",fields).status_code,302)
        sub=Subscription.objects.get();self.assertTrue(sub.consent_at)
        p=self.phone;p.pk="DEMO-MATCH";p.brand="Samsung";p.model="Example fold";p.published=False;p.save(force_insert=True)
        Photo.objects.create(device=p,demo_asset="AR-101.webp",caption="Demo")
        p.published=True
        with self.captureOnCommitCallbacks(execute=True):p.save()
        match_events();match_events()
        deliveries=Delivery.objects.filter(subscriber=sub);self.assertEqual(deliveries.count(),3)
        self.assertTrue(deliveries.first().payload["image"])
        self.assertEqual(deliveries.first().payload["price"],52900)
        p.pk="DEMO-OVER-BUDGET";p.price=70000;p.save(force_insert=True);match_events()
        self.assertEqual(deliveries.count(),3)
        self.c.post(f"/unsubscribe/{sub.token}/")
        self.assertFalse(Subscription.objects.get().consent)
        self.assertFalse(deliveries.filter(status="queued").exists())

    def test_pages_filters_tradein(self):
        for path in ["/","/sell","/catalog/","/phones/AR-101/"]:
            self.assertEqual(self.c.get(path).status_code,200)
        for path, condition in [
            ("/catalog/", "new"),
            ("/catalog/second-hand/", "second-hand"),
            ("/catalog/refurbished/", "refurbished"),
        ]:
            result = self.c.get(path)
            self.assertEqual(
                set(result.context["phones"].values_list("condition", flat=True)),
                {condition},
            )
        r=self.c.get("/catalog/second-hand/",dict(brand="Apple",q="iPhone 17",min=30000,max=55000,battery=91,storage="256 GB",grade="Good",colour="Lavender",state="available",sort="low"))
        self.assertEqual([x.pk for x in r.context["phones"]],["AR-101"])
        self.assertContains(self.c.get("/catalog/?q=nomatch"),"No matching phones")
        self.assertContains(self.c.get("/phones/AR-101/"),"Alternate model view")
        answers=dict(unit="AR-101",memory="128",bodyGrade="excellent",working="working",access="both",screen="clear",battery="excellent",charge="normal")
        self.assertEqual(self.c.post("/api/quote",answers,content_type="application/json").json()["low"],24100)
        self.assertEqual(self.c.post("/api/quote",{**answers,"screen":"invalid"},content_type="application/json").status_code,400)

class LastUnit(TransactionTestCase):
    def test_concurrent_buyers_and_replay(self):
        # Separate database connections contend for the same physical inventory ID.
        phone=Device.objects.create(unit="LAST",brand="Apple",model="Demo",ram="8 GB",storage="128 GB",colour="Blue",original_price=12000,price=9000,battery=90,grade="Good",age_months=5,published=True)
        users=[User.objects.create_user("a"),User.objects.create_user("b")]
        keys=[uuid.uuid4(),uuid.uuid4()];gate=Barrier(2)
        items=[{"unit":phone.pk,"kit":False,"warranty":False}]
        def buy(i):
            try:
                gate.wait()
                try:return checkout(users[i],keys[i],items).id
                except Unavailable:return None
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(buy,[0,1]))
        self.assertEqual(sum(x is not None for x in results),1)
        winner=next(i for i,r in enumerate(results) if r)
        self.assertEqual(checkout(users[winner],keys[winner],items).pk,keys[winner])
        with self.assertRaises(Unavailable):checkout(users[1-winner],keys[winner],items)
        self.assertEqual(Order.objects.count(),1);self.assertEqual(OrderLine.objects.count(),1)
        phone.refresh_from_db();self.assertEqual(phone.state,"sold")

