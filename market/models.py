import uuid
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone

def inspection_video_path(instance, filename):
    from pathlib import Path
    return f"devices/videos/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Device(models.Model):
    STATES=[("available","Available"),("reserved","Reserved"),("sold","Sold out")]
    class Condition(models.TextChoices):
        NEW = "new", "New"
        USED = "second-hand", "Second-hand"
        REFURBISHED = "refurbished", "Refurbished"

    certified=models.BooleanField(default=False,help_text="Verify the refurbishment certificate before enabling.")
    packaging=models.CharField(max_length=12, choices=[("","Standard"),("open","Open box"),("display","Demo unit")],blank=True)
    steal_deal=models.BooleanField(default=False)
    finance_options=models.CharField(max_length=200,blank=True,help_text="Approved lender and EMI options for this unit.")
    payment_benefits=models.CharField(max_length=240,blank=True,help_text="Confirmed UPI, direct payment or bank transfer benefits.")
    TEST_RESULTS=[("unchecked","Not checked"),("pass","Passed"),("fault","Fault found")]
    display_test=models.CharField(max_length=12,choices=TEST_RESULTS,default="unchecked")
    camera_test=models.CharField(max_length=12,choices=TEST_RESULTS,default="unchecked")
    speaker_test=models.CharField(max_length=12,choices=TEST_RESULTS,default="unchecked")
    other_tests=models.CharField(max_length=240,blank=True)
    unit=models.SlugField(primary_key=True, max_length=48)
    condition=models.CharField(max_length=12, choices=Condition.choices, default=Condition.USED)
    brand=models.CharField(max_length=50)
    model=models.CharField(max_length=100)
    ram=models.CharField(max_length=32)
    storage=models.CharField(max_length=32)
    colour=models.CharField(max_length=50)
    original_price=models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price=models.PositiveIntegerField(validators=[MinValueValidator(1)])
    battery=models.PositiveSmallIntegerField(validators=[MaxValueValidator(100)])
    grade=models.CharField(max_length=30,choices=[(v,v) for v in ("Very good","Good","Fair")])
    age_months=models.PositiveSmallIntegerField()
    warranty=models.CharField(max_length=160)
    bill=models.BooleanField(default=False)
    accessories=models.CharField(max_length=200)
    repairs=models.CharField(max_length=240)
    wear=models.TextField(max_length=600)
    inspection_video=models.FileField(upload_to=inspection_video_path, blank=True,
        help_text="Optional. Upload an MP4 or WebM inspection clip, up to 40 MB.")

    state=models.CharField(max_length=12,choices=STATES,default="available")
    reserved_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,editable=False,related_name="phone_holds")
    hold_until=models.DateTimeField(null=True,blank=True,db_index=True,editable=False)
    published=models.BooleanField(default=False)
    featured=models.BooleanField(default=False)
    demo=models.BooleanField(default=True)
    created=models.DateTimeField(default=timezone.now)
    sold_at=models.DateTimeField(null=True,blank=True,editable=False)
    class Meta:
        ordering=["-created"]
        constraints=[models.CheckConstraint(condition=Q(price__gte=1)&Q(original_price__gte=F("price"))&Q(battery__lte=100),name="valid_device_values")]
    def __str__(self): return f"{self.unit} · {self.model}"
    @property
    def quantity(self): return int(self.state=="available")
    @property
    def discount(self): return round(100*(1-self.price/self.original_price))
    @property
    def cover(self):
        uploaded = next((photo for photo in self.photos.all() if photo.image), None)
        if uploaded:return uploaded.url
        if not self.demo:return ""
        if self.demo and self.condition == self.Condition.NEW:
            from .manufacturer import photo_for
            manufacturer_photo = photo_for(self.model, self.colour)
            if manufacturer_photo:
                return manufacturer_photo
        photos = self.photos.all()
        if self.condition == self.Condition.USED:
            photo = next((item for item in photos if item.image), None)
            if photo:
                return photo.url
            if not self.demo:
                return ""
        photo=next(iter(photos),None)
        return photo.url if photo else ""

    @property
    def alternate_cover(self):
        cover = self.cover
        return next((photo.url for photo in self.photos.all()
                     if (photo.image or (self.demo and photo.demo_asset)) and photo.url != cover), "")

    def save(self,*args,**kwargs):
        with transaction.atomic():
            old=Device.objects.filter(pk=self.pk).values("published","state").first()
            launch=self.published and self.state=="available" and (not old or not old["published"] or old["state"]!="available")
            if self.state=="sold" and not self.sold_at:self.sold_at=timezone.now()
            if self.state!="sold":self.sold_at=None
            if self.state!="reserved":self.reserved_by=None;self.hold_until=None
            super().save(*args,**kwargs)
            if launch: StockEvent.objects.create(device=self, awaiting_owner=getattr(self, "_owner_added_stock", False))
            if not self.published or self.state!="available":
                Delivery.objects.filter(event__device=self,status__in=["queued","retry","blocked"]).update(status="cancelled",last_error="Inventory unavailable.")
class Photo(models.Model):
    device=models.ForeignKey(Device,on_delete=models.CASCADE,related_name="photos")
    image=models.ImageField(upload_to="devices/%Y/%m/",blank=True)
    demo_asset=models.CharField(max_length=100,blank=True,editable=False)
    angle=models.CharField(max_length=16,blank=True,choices=[(v,v.title()) for v in ("front","back","inner screen","cover screen","hinge","wear")])
    caption=models.CharField(max_length=120)
    class Meta: ordering=["pk"]
    @property
    def url(self):return self.image.url if self.image else "/images/"+self.demo_asset
    def __str__(self):return self.caption
class Favourite(models.Model):
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    device=models.ForeignKey(Device,on_delete=models.CASCADE)
    class Meta: unique_together=[("user","device")]
class Order(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4)
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    fingerprint=models.CharField(max_length=64)
    total=models.PositiveIntegerField()
    status=models.CharField(max_length=24,choices=[(v,v) for v in ("Confirmed","Preparing","Dispatched","Completed")],default="Confirmed")
    created=models.DateTimeField(auto_now_add=True)
    email_updates=models.BooleanField(default=False,editable=False)
    payment=models.CharField(max_length=20,choices=[("none","No payment collected"),("received","Payment receipt verified")],default="none")
    referral=models.ForeignKey("Delivery",null=True,blank=True,on_delete=models.SET_NULL,editable=False)
    def __str__(self):return f"{self.user} · ₹{self.total}"
    def save(self,*args,**kwargs):
        previous=Order.objects.filter(pk=self.pk).values("status","payment").first()
        super().save(*args,**kwargs)
        if not previous or previous["status"]!=self.status:
            OrderNotice.objects.create(order=self,status=self.status,mode=settings.ALERT_MODE,dispatch="queued" if self.email_updates else "in_app")
        if self.payment=="received" and (not previous or previous["payment"]!="received"):
            OrderNotice.objects.create(order=self,status="Payment confirmed",mode=settings.ALERT_MODE,dispatch="queued" if self.email_updates else "in_app")
class OrderNotice(models.Model):
    order=models.ForeignKey(Order,on_delete=models.CASCADE,related_name="notices")
    mode=models.CharField(max_length=10,default="demo")
    dispatch=models.CharField(max_length=20,default="in_app")
    attempts=models.PositiveIntegerField(default=0)
    due=models.DateTimeField(default=timezone.now)
    provider_id=models.CharField(max_length=150,blank=True)
    updated=models.DateTimeField(auto_now=True)
    status=models.CharField(max_length=24)
    created=models.DateTimeField(auto_now_add=True)

class OrderLine(models.Model):
    order=models.ForeignKey(Order,on_delete=models.CASCADE,related_name="lines")
    device=models.OneToOneField(Device,on_delete=models.PROTECT)
    title=models.CharField(max_length=100)
    total=models.PositiveIntegerField()
    kit=models.BooleanField(default=False)
    warranty=models.BooleanField(default=False)
class Subscription(models.Model):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,null=True,blank=True)
    name=models.CharField(max_length=100)
    email=models.EmailField()
    whatsapp=models.CharField(max_length=16,blank=True,validators=[RegexValidator(r"^\+[1-9]\d{7,14}$","Use international format, for example +91 followed by the number.")])
    brands=models.CharField(max_length=240,blank=True,help_text="Comma-separated. Leave blank for all brands.")
    storage_wanted=models.CharField(max_length=32,blank=True)
    grade_wanted=models.CharField(max_length=30,blank=True,choices=Device._meta.get_field("grade").choices)
    models_wanted=models.CharField(max_length=240,blank=True,help_text="Comma-separated. Leave blank for all models.")
    minimum=models.PositiveIntegerField(default=0)
    maximum=models.PositiveIntegerField(default=200000)
    email_alerts=models.BooleanField(default=False)
    whatsapp_alerts=models.BooleanField(default=False)
    push_alerts=models.BooleanField(default=False)
    consent=models.BooleanField(default=False)
    consent_at=models.DateTimeField(null=True,blank=True,editable=False)
    token=models.UUIDField(default=uuid.uuid4,unique=True,editable=False)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["email"],condition=Q(user__isnull=True),name="unique_guest_subscription_email")]
    def clean(self):
        from django.core.exceptions import ValidationError
        if self.minimum>self.maximum:raise ValidationError("Minimum budget exceeds maximum.")
        if self.whatsapp_alerts and not self.whatsapp:raise ValidationError("Enter a WhatsApp number for WhatsApp alerts.")
        if self.consent and not any((self.email_alerts,self.whatsapp_alerts,self.push_alerts)):raise ValidationError("Choose at least one channel.")
    def save(self,*args,**kwargs):
        if self.consent and not self.consent_at:self.consent_at=timezone.now()
        if not self.consent:self.consent_at=None
        super().save(*args,**kwargs)
        allowed=[c for c in ("email","whatsapp","push") if self.consent and getattr(self,c+"_alerts")]
        self.deliveries.filter(status__in=["queued","retry","blocked"]).exclude(channel__in=allowed).update(status="cancelled")
class StockEvent(models.Model):
    awaiting_owner=models.BooleanField(default=False)
    notified_at=models.DateTimeField(null=True, blank=True)
    device=models.ForeignKey(Device,on_delete=models.CASCADE)
    created=models.DateTimeField(auto_now_add=True)
    processed=models.BooleanField(default=False)
class Delivery(models.Model):
    event=models.ForeignKey(StockEvent,on_delete=models.CASCADE)
    subscriber=models.ForeignKey(Subscription,on_delete=models.CASCADE,related_name="deliveries")
    channel=models.CharField(max_length=12)
    payload=models.JSONField()
    status=models.CharField(max_length=20,default="queued")
    attempts=models.PositiveIntegerField(default=0)
    provider_id=models.CharField(max_length=150,blank=True)
    template_key=models.CharField(max_length=80,blank=True)
    delivered_at=models.DateTimeField(null=True,blank=True)
    last_error=models.CharField(max_length=240,blank=True)
    mode=models.CharField(max_length=10,default="live")
    next_attempt=models.DateTimeField(default=timezone.now,db_index=True)
    claimed_at=models.DateTimeField(null=True,blank=True)
    updated=models.DateTimeField(auto_now=True)
    class Meta:unique_together=[("event","subscriber","channel")]

class PushBrowser(models.Model):
    subscriber=models.OneToOneField(Subscription,on_delete=models.CASCADE)
    endpoint=models.URLField(max_length=2048,unique=True)
    keys=models.JSONField()

class AlertWorker(models.Model):
    heartbeat=models.DateTimeField(null=True)
    paused=models.BooleanField(default=False)
    mode=models.CharField(max_length=10,default="demo")

class StoreSettings(models.Model):
    banner=models.CharField(max_length=180,blank=True)
    support_number=models.CharField(max_length=16,blank=True,validators=[RegexValidator(r"^[1-9]\d{7,14}$","Enter international digits without punctuation.")])
    email_enabled=models.BooleanField(default=True)
    whatsapp_enabled=models.BooleanField(default=True)
    push_enabled=models.BooleanField(default=True)
    max_daily_alerts=models.PositiveSmallIntegerField(default=6,validators=[MinValueValidator(1),MaxValueValidator(100)])
    email_heading=models.CharField(max_length=90,default="Fresh stock at ReCellx")
    whatsapp_template=models.SlugField(blank=True,max_length=120,help_text="Name of a Meta-approved stock template. Leave blank to use the environment setting.")
    def __str__(self):return "Homepage, support and automation settings"
class Review(models.Model):
    name=models.CharField(max_length=80)
    text=models.CharField(max_length=400)
    published=models.BooleanField(default=False)


class PaymentReceipt(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="receipts")
    amount = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    method = models.CharField(max_length=12, choices=[("upi","UPI"),("bank","Bank transfer"),("cash","Cash"),("card","Card")])
    reference = models.CharField(max_length=100)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order","reference"], name="unique_order_receipt")]

class StoreLead(models.Model):
    KINDS=[(k,k.title()) for k in ("buy","sell","exchange","finance","visit","reservation")]
    STAGES=[(k,k.title()) for k in ("new","contacted","scheduled","converted","closed")]
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    kind=models.CharField(max_length=14,choices=KINDS)
    device=models.ForeignKey(Device,null=True,blank=True,on_delete=models.PROTECT)
    name=models.CharField(max_length=80)
    whatsapp=models.CharField(max_length=16,validators=[RegexValidator(r"^\+[1-9]\d{7,14}$","Use international format, e.g. +91 followed by ten digits.")])
    visit_date=models.DateField(null=True,blank=True)
    slot=models.CharField(max_length=24,blank=True)
    note=models.TextField(max_length=700,blank=True)
    consent=models.BooleanField(default=False)
    stage=models.CharField(max_length=12,choices=STAGES,default="new")
    assigned_to=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,limit_choices_to={"is_staff":True})
    follow_up=models.DateField(null=True,blank=True)
    created=models.DateTimeField(auto_now_add=True)
    payment_state=models.CharField(max_length=16,default="demo",choices=[(x,x.title()) for x in ("demo","pending","paid","expired","review")])
    payment_link=models.CharField(max_length=100,blank=True)
    payment_reference=models.CharField(max_length=100,blank=True)
    confirmation=models.CharField(max_length=20,default="none",choices=[(x,x.title()) for x in ("none","queued","processing","accepted","simulated","review","blocked")])
    token_amount=models.PositiveIntegerField(default=0)
    agreed_price=models.PositiveIntegerField(null=True,blank=True)
    hold_expires=models.DateTimeField(null=True,blank=True)
    valuation=models.JSONField(default=dict,blank=True)
    class Meta: ordering=["-created"]

class TradePhoto(models.Model):
    lead=models.ForeignKey(StoreLead,on_delete=models.CASCADE,related_name="photos")
    image=models.ImageField(upload_to="private-trades/%Y/%m/")
