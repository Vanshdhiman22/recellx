import hashlib
import hmac
import json
import os


from django.urls import reverse
import requests
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Device, StoreLead


def payments_enabled():
    return (not settings.PUBLIC_DEMO and os.getenv("RESERVATION_PAYMENTS")=="live"
            and settings.RESERVATION_TERMS and all(os.getenv(key) for key in
            ("RAZORPAY_KEY_ID","RAZORPAY_KEY_SECRET","RAZORPAY_WEBHOOK_SECRET")))


def create_link(lead):
    try:
        response=requests.post("https://api.razorpay.com/v1/payment_links",
            auth=(os.environ["RAZORPAY_KEY_ID"],os.environ["RAZORPAY_KEY_SECRET"]),
            json={"amount":lead.token_amount*100,"currency":"INR","reference_id":str(lead.pk),
                  "description":f"Reservation for {lead.device_id}","expire_by":int(lead.hold_expires.timestamp()),
                  "callback_url":settings.ALERT_ORIGIN.rstrip("/")+reverse("store_receipt"),"callback_method":"get","accept_partial":False},timeout=10)
        response.raise_for_status()
        data=response.json()
        lead.payment_link=data["id"]
        lead.save(update_fields=["payment_link"])
        return data["short_url"]
    except (requests.RequestException,KeyError,ValueError):
        StoreLead.objects.filter(pk=lead.pk,payment_state="pending").update(payment_state="review")
        return None


@csrf_exempt
@require_POST
@transaction.atomic
def webhook(request):
    secret=os.getenv("RAZORPAY_WEBHOOK_SECRET")
    if not secret or not payments_enabled(): return HttpResponse(status=403)
    signature=hmac.new(secret.encode(),request.body,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature,request.headers.get("X-Razorpay-Signature","")):return HttpResponse(status=403)
    try:
        message=json.loads(request.body)
        if message["event"]!="payment_link.paid":return HttpResponse(status=200)
        link=message["payload"]["payment_link"]["entity"]
        payment=message["payload"]["payment"]["entity"]
        lead=StoreLead.objects.select_for_update().filter(payment_link=link["id"],kind="reservation").first()
        if not lead:return HttpResponse(status=409)
        if lead.payment_state=="paid" and lead.payment_reference==payment["id"]:return HttpResponse(status=200)
        phone=Device.objects.select_for_update().get(pk=lead.device_id)
        valid=(lead.payment_state=="pending" and payment["amount"]==lead.token_amount*100 and payment["currency"]=="INR"
               and payment["status"]=="captured" and link["reference_id"]==str(lead.pk) and phone.state=="reserved"
               and phone.hold_until==lead.hold_expires and timezone.now()<lead.hold_expires)
        lead.payment_reference=payment["id"]
        if valid:
            # Keep paid units reserved until the store honours the visit or resolves cancellation.
            phone.hold_until=None
            phone.save(update_fields=["hold_until"])
            lead.payment_state="paid"
            lead.confirmation="queued"
        else:lead.payment_state="review"
        lead.save(update_fields=["payment_state","payment_reference","confirmation"])
    except (KeyError,TypeError,ValueError):return HttpResponse(status=400)
    return HttpResponse(status=200)


def send_confirmation():
    with transaction.atomic():
        lead=StoreLead.objects.select_for_update().filter(confirmation="queued",consent=True).order_by("created").first()
        if not lead:return
        if lead.payment_state=="demo" or settings.ALERT_MODE=="demo":
            lead.confirmation="simulated"
        elif lead.payment_state=="paid" and all(os.getenv(k) for k in ("ALERT_META_PHONE_ID","ALERT_META_TOKEN","ALERT_META_VERSION","RESERVATION_META_TEMPLATE","ALERT_META_LANGUAGE")):
            lead.confirmation="processing"
        else:lead.confirmation="blocked"
        lead.save(update_fields=["confirmation"])
    if lead.confirmation!="processing":return
    try:
        params=[{"type":"text","text":str(v)} for v in (lead.device_id,lead.token_amount,lead.pk)]
        reply=requests.post(f"https://graph.facebook.com/{os.environ['ALERT_META_VERSION']}/{os.environ['ALERT_META_PHONE_ID']}/messages",
            headers={"Authorization":"Bearer "+os.environ["ALERT_META_TOKEN"]},
            json={"messaging_product":"whatsapp","to":lead.whatsapp.lstrip("+"),"type":"template",
                  "template":{"name":os.environ["RESERVATION_META_TEMPLATE"],"language":{"code":os.environ["ALERT_META_LANGUAGE"]},
                              "components":[{"type":"body","parameters":params}]}},timeout=10)
        reply.raise_for_status()
        state="accepted"
    except requests.RequestException:state="review"
    StoreLead.objects.filter(pk=lead.pk,confirmation="processing").update(confirmation=state)
