import hashlib
import json
from django.db import transaction
from django.conf import settings
from django.core.exceptions import ValidationError
from .models import Device, Order, OrderLine, StockEvent, Subscription, Delivery

KIT_PRICE = 1999
EXTENDED_COVER_PRICE = 1499


def purchase_total(phone, options):
    return phone.price + KIT_PRICE * options["kit"] + EXTENDED_COVER_PRICE * options["warranty"]

def eligible(phone,sub):
    def matches(values,term):
        return not values.strip() or term.casefold() in {v.strip().casefold() for v in values.split(",")}
    return (phone.published and phone.state=="available" and sub.consent and (sub.user_id is None or sub.user.is_active)
            and sub.minimum<=phone.price<=sub.maximum and matches(sub.brands,phone.brand)
            and matches(sub.models_wanted,phone.model) and matches(sub.storage_wanted,phone.storage)
            and matches(sub.grade_wanted,phone.grade))

def match_event(event):
    phone = event.device
    count = 0
    if phone.published and phone.state == "available":
        subscriptions = Subscription.objects.filter(consent=True, minimum__lte=phone.price, maximum__gte=phone.price).select_related("user")
        payload = {"model": phone.model, "image": phone.cover, "price": phone.price, "battery": phone.battery,
                   "condition": phone.grade, "url": "/phones/" + phone.unit + "/"}
        for sub in subscriptions:
            if not eligible(phone, sub):
                continue
            for channel in ("email", "whatsapp", "push"):
                if getattr(sub, channel + "_alerts"):
                    _, created = Delivery.objects.get_or_create(event=event, subscriber=sub, channel=channel,
                        defaults={"mode": settings.ALERT_MODE, "payload": payload,
                                  "template_key": "stock_arrival_pending_approval" if channel == "whatsapp" else ""})
                    count += int(created)
    event.processed = True
    event.save(update_fields=["processed"])
    return count


@transaction.atomic
def match_events():
    for event in StockEvent.objects.select_for_update().filter(processed=False, awaiting_owner=False).select_related("device"):
        match_event(event)

class Unavailable(Exception):pass

def expire_holds():
    from django.utils import timezone
    from .models import StoreLead
    StoreLead.objects.filter(payment_state="pending",hold_expires__lte=timezone.now()).update(payment_state="expired")
    Device.objects.filter(state="reserved",hold_until__lte=timezone.now()).update(state="available",reserved_by=None,hold_until=None)

@transaction.atomic
def reserve_cart(user,units):
    from django.utils import timezone
    from datetime import timedelta
    expire_holds()
    if not units or len(units)>3:raise Unavailable("Select one to three phones for a checkout hold.")
    owned=Device.objects.filter(reserved_by=user,state="reserved").values_list("pk",flat=True)
    if len(set(owned)|set(units))>3:raise Unavailable("Three units are already on hold.")
    for unit in sorted(units):
        if Device.objects.filter(pk=unit,reserved_by=user,state="reserved",hold_until__gt=timezone.now()).exists():continue
        if not Device.objects.filter(pk=unit,published=True,state="available").update(state="reserved",reserved_by=user,hold_until=timezone.now()+timedelta(minutes=5)):
            raise Unavailable("Another buyer already holds or purchased a phone.")


@transaction.atomic
def checkout(user,key,items,expected_total=None,email_updates=False):
    if not isinstance(items,list) or not 1<=len(items)<=30:raise ValidationError("Choose at least one available phone.")
    unique=set()
    for item in items:
        if not isinstance(item,dict) or set(item)!={"unit","kit","warranty"} or not isinstance(item["unit"],str) or item["unit"] in unique or any(type(item[k]) is not bool for k in ("kit","warranty")):raise ValidationError("Invalid cart.")
        unique.add(item["unit"])
    fingerprint=hashlib.sha256(json.dumps(sorted(items,key=lambda x:x["unit"]),sort_keys=True).encode()).hexdigest()
    existing=Order.objects.filter(pk=key).first()
    if existing:
        if existing.user_id!=user.pk or existing.fingerprint!=fingerprint:raise Unavailable("Order reference already used.")
        return existing
    expire_holds()
    order=Order.objects.create(id=key,user=user,total=0,fingerprint=fingerprint,email_updates=email_updates)
    for item in items:
        from django.db.models import Q
        allowed=Q(state="available")|Q(state="reserved",reserved_by=user,hold_until__isnull=False)
        phone=Device.objects.filter(allowed,pk=item["unit"],published=True).first()
        if not phone:raise Unavailable("A phone in your cart is no longer available.")
        if OrderLine.objects.filter(device=phone).exists():raise Unavailable("This unit already has an order.")
        from django.utils import timezone
        if Device.objects.filter(allowed,pk=phone.pk,published=True).update(state="sold",sold_at=timezone.now(),reserved_by=None,hold_until=None)!=1:raise Unavailable("Unit unavailable.")
        Delivery.objects.filter(event__device=phone,status__in=["queued","retry","blocked"]).update(status="cancelled",last_error="Unit purchased.")
        price=purchase_total(phone,item)
        OrderLine.objects.create(order=order,device=phone,title=phone.model,total=price,kit=item["kit"],warranty=item["warranty"])
        order.total+=price
    if expected_total is not None and expected_total!=order.total:raise Unavailable("A price changed. Review the updated total and confirm again.")
    order.save(update_fields=["total"])
    return order

