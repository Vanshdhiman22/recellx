"""Stock automation: demo and live are separate, immutable job modes."""
import base64
import json
import os
import shutil
import subprocess
from datetime import timedelta
from html import escape
from urllib.parse import urlsplit
import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from .models import AlertWorker,Delivery,PushBrowser,StoreSettings,OrderNotice
from django.core import signing
from .services import eligible,match_events,expire_holds

REQUIRED={
    "email":("ALERT_RESEND_KEY","ALERT_EMAIL_FROM"),
    "whatsapp":("ALERT_META_TOKEN","ALERT_META_PHONE_ID","ALERT_META_VERSION","ALERT_META_TEMPLATE","ALERT_META_LANGUAGE"),
    "push":("ALERT_VAPID_SUBJECT","ALERT_VAPID_PUBLIC","ALERT_VAPID_PRIVATE"),
}
class TransportFailure(Exception):
    def __init__(self,state,reason):
        super().__init__(reason)
        self.state=state

def missing(channel):
    result=[name for name in REQUIRED[channel] if not os.getenv(name)]
    cfg=StoreSettings.objects.first()
    if cfg and cfg.whatsapp_template and "ALERT_META_TEMPLATE" in result:result.remove("ALERT_META_TEMPLATE")
    if not settings.ALERT_ORIGIN.startswith("https://"):result.append("APERTURE_PUBLIC_ORIGIN (HTTPS)")
    if channel=="push" and (not shutil.which("node") or not (settings.BASE_DIR/"push-adapter/node_modules/web-push").is_dir()):
        result.append("Node.js web-push adapter")
    return result

def validate_browser(data):
    if not isinstance(data,dict):raise ValueError("Invalid browser subscription.")
    endpoint=data.get("endpoint","")
    if not isinstance(endpoint,str) or len(endpoint)>2048:raise ValueError("Invalid endpoint.")
    u=urlsplit(endpoint)
    domains=("fcm.googleapis.com","push.services.mozilla.com","push.apple.com","notify.windows.com")
    if u.scheme!="https" or u.username or u.password or u.port not in (None,443) or not any(u.hostname==d or (d!="fcm.googleapis.com" and (u.hostname or "").endswith("."+d)) for d in domains):
        raise ValueError("Unsupported browser push service.")
    keys=data.get("keys")
    if not isinstance(keys,dict):raise ValueError("Missing browser keys.")
    for key,size in (("auth",16),("p256dh",65)):
        value=keys.get(key)
        if not isinstance(value,str) or len(value)>100:raise ValueError("Invalid key.")
        raw=base64.b64decode(value+"="*(-len(value)%4),altchars=b"-_",validate=True)
        if len(raw)!=size or key=="p256dh" and raw[0]!=4:raise ValueError("Invalid key.")
    return {"endpoint":endpoint,"keys":{k:keys[k] for k in ("auth","p256dh")}}

def preview(job):
    phone=job.event.device
    origin=settings.ALERT_ORIGIN
    ref=signing.dumps(job.pk,salt="stock-ref")
    return {"model":phone.model,"unit":phone.unit,"image":(phone.cover if phone.cover.startswith("https://") else origin+phone.cover) if phone.cover else "",
            "price":phone.price,"condition":phone.grade,"battery":phone.battery,
            "url":origin+"/phones/"+phone.unit+"/?ref="+ref,"ref":ref,"storage":phone.storage,"warranty":phone.warranty,"title":phone.model+" · "+phone.storage+" is available",
            "body":f"₹{phone.price:,} · {phone.grade} condition · {phone.battery}% battery · {phone.warranty}"}

def classify(status):
    if 200<=status<300:return
    if status==429:raise TransportFailure("retry","Provider rate limit.")
    if status in (401,403):raise TransportFailure("blocked","Provider rejected credentials or permissions.")
    if status in (404,410):raise TransportFailure("failed","Recipient endpoint or provider resource is unavailable.")
    if status==0 or status>=500 or status==408:raise TransportFailure("review","Provider outcome uncertain; check provider logs.")
    raise TransportFailure("failed",f"Provider rejected request (HTTP {status}).")

def live_transport(job,data):
    if missing(job.channel):raise TransportFailure("blocked","Channel configuration is incomplete.")
    sub=job.subscriber
    if job.channel=="push":
        browser=PushBrowser.objects.filter(subscriber=sub).first()
        if not browser:raise TransportFailure("blocked","Subscriber has not enrolled a browser.")
        info=validate_browser({"endpoint":browser.endpoint,"keys":browser.keys})
        try:
            proc=subprocess.run(["node",str(settings.BASE_DIR/"push-adapter/send.js")],input=json.dumps({"subscription":info,"payload":data}),capture_output=True,text=True,timeout=18,check=True)
            classify(int(json.loads(proc.stdout)["status"]))
        except (subprocess.SubprocessError,ValueError,KeyError,OSError):raise TransportFailure("review","Browser push outcome uncertain.")
        return ""
    if job.channel=="email":
        url="https://api.resend.com/emails"
        headers={"Authorization":"Bearer "+os.environ["ALERT_RESEND_KEY"],"Idempotency-Key":f"aperture-stock-{job.pk}"}
        unsubscribe=settings.ALERT_ORIGIN+f"/unsubscribe/{sub.token}/"
        heading=StoreSettings.objects.first()
        heading=heading.email_heading if heading else "Fresh stock at ReCellx"
        letter=f"""<div style="max-width:560px;margin:auto;background:#101319;color:#eef0f3;font:16px/1.6 Arial;padding:24px;border-radius:16px"><p>{escape(heading)}</p><h1>{escape(data["title"])}</h1><img style="width:100%;height:auto;border-radius:8px" src="{escape(data["image"])}" alt="{escape(data["model"])}"><p>{escape(data["body"])}</p><p><a style="display:inline-block;background:#456bde;color:white;padding:12px 22px;border-radius:24px" href="{escape(data["url"])}">View this phone</a></p><a style="color:#adc4ff" href="{escape(unsubscribe)}">Unsubscribe</a></div>"""
        body={"from":os.environ["ALERT_EMAIL_FROM"],"to":[sub.email],"subject":data["title"],"html":letter,
              "text":data["title"]+"\n"+data["body"]+"\n"+data["url"]+"\nUnsubscribe: "+unsubscribe}
    else:
        url="https://graph.facebook.com/"+os.environ["ALERT_META_VERSION"]+"/"+os.environ["ALERT_META_PHONE_ID"]+"/messages"
        headers={"Authorization":"Bearer "+os.environ["ALERT_META_TOKEN"]}
        cfg=StoreSettings.objects.first()
        template=(cfg.whatsapp_template if cfg else "") or os.environ["ALERT_META_TEMPLATE"]
        params=[{"type":"text","text":str(v)} for v in (data["model"],data["storage"],data["price"],data["battery"],data["condition"],data["warranty"])]
        body={"messaging_product":"whatsapp","to":sub.whatsapp.lstrip("+"),"type":"template","template":{
            "name":template,"language":{"code":os.environ["ALERT_META_LANGUAGE"]},"components":[
            {"type":"header","parameters":[{"type":"image","image":{"link":data["image"]}}]},
            {"type":"body","parameters":params},{"type":"button","sub_type":"url","index":"0","parameters":[{"type":"text","text":data["unit"]+"/?ref="+data["ref"]}]}]}}
    try:
        response=requests.post(url,headers=headers,json=body,timeout=(4,12),allow_redirects=False)
        classify(response.status_code)
        result=response.json()
        return result["id"] if job.channel=="email" else result["messages"][0]["id"]
    except (requests.RequestException,ValueError,KeyError,IndexError):
        raise TransportFailure("review","Unconfirmed provider response; inspect provider logs before any resend.")

def process_one(transport=None):
    now=timezone.now()
    with transaction.atomic():
        health,_=AlertWorker.objects.get_or_create(pk=1)
        if health.paused:return False
        job=Delivery.objects.select_for_update(of=("self",)).filter(status__in=("queued","retry","blocked"),mode=settings.ALERT_MODE,next_attempt__lte=now).select_related("subscriber__user","event__device").order_by("next_attempt","pk").first()
        if not job:return False
        sub,phone=job.subscriber,job.event.device
        newer=phone.stockevent_set.filter(pk__gt=job.event_id).exists()
        if newer or not eligible(phone,sub) or not getattr(sub,job.channel+"_alerts"):
            job.status="cancelled";job.last_error="Stock or subscriber eligibility changed.";job.save();return True
        config=StoreSettings.objects.first()
        if config and not getattr(config,job.channel+"_enabled"):
            job.status="blocked";job.last_error="Channel disabled by owner.";job.next_attempt=now+timedelta(minutes=5);job.save();return True
        if config:
            recent=Delivery.objects.filter(subscriber=sub,channel=job.channel,mode=job.mode,status__in=["accepted","delivered","simulated","processing"],updated__gt=now-timedelta(days=1)).order_by("updated")
            if recent.count()>=config.max_daily_alerts:
                job.status="retry";job.last_error="Subscriber daily frequency cap.";job.next_attempt=recent.first().updated+timedelta(days=1);job.save();return True
        job.payload=preview(job)
        if job.mode=="demo":
            job.status="simulated";job.last_error="";job.attempts+=1;job.save();return True
        if job.mode!="live" or not transport and missing(job.channel):
            job.status="blocked";job.last_error="Waiting for live configuration.";job.next_attempt=now+timedelta(minutes=15);job.save();return True
        if not job.payload["image"]:
            job.status="blocked";job.last_error="Add a product image.";job.next_attempt=now+timedelta(minutes=15);job.save();return True
        job.status="processing";job.claimed_at=now;job.attempts+=1
        if job.channel=="whatsapp":job.template_key=os.getenv("ALERT_META_TEMPLATE","")
        job.save()
    # Claim is durable before external I/O. Ambiguous outcomes are never automatically replayed.
    state,reason,provider="accepted","",""
    try:
        job=Delivery.objects.select_related("subscriber__user","event__device").get(pk=job.pk)
        if job.event.device.stockevent_set.filter(pk__gt=job.event_id).exists() or not eligible(job.event.device,job.subscriber) or not getattr(job.subscriber,job.channel+"_alerts"):
            raise TransportFailure("cancelled","Consent, preferences or inventory changed.")
        job.payload=preview(job)
        Delivery.objects.filter(pk=job.pk).update(payload=job.payload)
        provider=(transport or live_transport)(job,job.payload)
    except TransportFailure as err:
        state,reason=err.state,str(err)
        if state=="retry" and job.attempts>=5:state="failed"
    except Exception:
        state,reason="review","Unexpected transport outcome; manual review required."
    Delivery.objects.filter(pk=job.pk,status="processing").update(status=state,last_error=reason,provider_id=provider,updated=timezone.now(),
        next_attempt=now+timedelta(seconds=900 if state=="blocked" else min(3600,30*2**min(job.attempts,6))))
    return True

def process_order_notice():
    now=timezone.now()
    with transaction.atomic():
        if AlertWorker.objects.filter(pk=1,paused=True).exists():return False
        notice=OrderNotice.objects.select_for_update(of=("self",)).filter(mode=settings.ALERT_MODE,dispatch__in=["queued","retry","blocked"],due__lte=now).select_related("order__user").order_by("due").first()
        if not notice:return False
        if not notice.order.email_updates or not notice.order.user.is_active:
            notice.dispatch="cancelled";notice.save();return True
        cfg=StoreSettings.objects.first()
        if (cfg and not cfg.email_enabled) or (notice.mode=="live" and missing("email")):
            notice.dispatch="blocked";notice.due=now+timedelta(minutes=15);notice.save();return True
        notice.attempts+=1
        if notice.mode=="demo":
            notice.dispatch="simulated";notice.save();return True
        notice.dispatch="processing";notice.save()
    state="accepted";provider=""
    try:
        notice.order.refresh_from_db()
        if not notice.order.email_updates:raise TransportFailure("cancelled","Order emails disabled.")
        order=notice.order
        response=requests.post("https://api.resend.com/emails",headers={"Authorization":"Bearer "+os.environ["ALERT_RESEND_KEY"],"Idempotency-Key":f"aperture-order-{notice.pk}"},json={"from":os.environ["ALERT_EMAIL_FROM"],"to":[order.user.email],"subject":"ReCellx order · "+notice.status,"text":f"Order {order.pk}: {notice.status}. Total ₹{order.total:,}. Order history: {settings.ALERT_ORIGIN}/account/"},timeout=(4,12),allow_redirects=False)
        classify(response.status_code);provider=response.json()["id"]
    except TransportFailure as err:state=err.state
    except (requests.RequestException,ValueError,KeyError):state="review"
    if state=="retry" and notice.attempts>=5:state="failed"
    OrderNotice.objects.filter(pk=notice.pk,dispatch="processing").update(dispatch=state,provider_id=provider,updated=now,due=now+timedelta(seconds=60*min(16,2**notice.attempts)))
    return True

def sweep():
    from .reservation import send_confirmation
    send_confirmation()
    expire_holds()
    now=timezone.now()
    AlertWorker.objects.update_or_create(pk=1,defaults={"heartbeat":now,"mode":settings.ALERT_MODE})
    Delivery.objects.filter(status="processing",claimed_at__lt=now-timedelta(minutes=5)).update(status="review",last_error="Worker interrupted; confirm provider outcome before retrying.")
    OrderNotice.objects.filter(dispatch="processing",updated__lt=now-timedelta(minutes=5)).update(dispatch="review")
    match_events()
    for _ in range(25):
        if not process_order_notice():break
    for _ in range(50):
        if not process_one():break

