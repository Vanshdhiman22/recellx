import base64
import time
import hashlib
import hmac
import json
import os
from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.contrib import admin,messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.db.models import Count,Sum
from collections import Counter
from django.http import HttpResponse,JsonResponse
from django.shortcuts import redirect,render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .alerts import REQUIRED,missing,preview,validate_browser
from .models import AlertWorker,Delivery,StockEvent,Subscription,PushBrowser,Order,StoreSettings,OrderNotice

def dashboard(request):
    if not request.user.is_superuser and not request.user.has_perm("market.view_delivery"):raise PermissionDenied
    state,_=AlertWorker.objects.get_or_create(pk=1)
    if request.method=="POST":
        if not request.user.is_superuser and not request.user.has_perm("market.change_delivery"):raise PermissionDenied
        action=request.POST.get("action")
        if action in ("pause","resume"):
            state.paused=action=="pause";state.save(update_fields=["paused"])
        elif action=="retry":
            Delivery.objects.filter(pk=request.POST.get("job"),status__in=["failed","retry","blocked"]).update(status="queued",attempts=0,next_attempt=timezone.now(),last_error="")
        elif action in ("accepted","not_sent","cancel"):
            if action=="cancel":
                Delivery.objects.filter(pk=request.POST.get("job"),status__in=["review","queued","blocked","retry","failed"]).update(status="cancelled",last_error="Closed by owner.",updated=timezone.now())
            else:
                state_name="accepted" if action=="accepted" else "queued"
                Delivery.objects.filter(pk=request.POST.get("job"),status="review").update(status=state_name,last_error="Reconciled by owner.",next_attempt=timezone.now(),updated=timezone.now())
        else:return HttpResponse("Invalid action",status=400)
        return redirect("/admin/automation/")
    jobs=list(Delivery.objects.select_related("event__device","subscriber").order_by("-pk")[:100])
    for j in jobs:
        j.display_payload=j.payload if j.payload.get("title") else preview(j)
        j.can_retry=j.status in ("failed","retry","blocked")
    context={**admin.site.each_context(request),"title":"Stock alert automation","state":state,"mode":settings.ALERT_MODE,
             "healthy":state.heartbeat and state.heartbeat>timezone.now()-timedelta(seconds=40),
             "jobs":jobs,"counts":Delivery.objects.values("mode","status").annotate(n=Count("pk")).order_by("mode","status"),
             "events":StockEvent.objects.select_related("device").annotate(matches=Count("delivery")).order_by("-pk")[:30],
             "channels":[(ch,missing(ch)) for ch in REQUIRED]}
    live=Delivery.objects.filter(mode="live")
    accepted=live.filter(status__in=["accepted","delivered"]).count()
    delivered=live.filter(status="delivered").count()
    failed=live.filter(status="failed").count()
    subs=Subscription.objects.filter(consent=True)
    wanted=Counter(t.strip().casefold() for text in subs.values_list("models_wanted",flat=True) for t in text.split(",") if t.strip())
    attributed=Order.objects.filter(referral__isnull=False)
    cfg=StoreSettings.objects.first()
    context.update(sub_count=subs.count(),channel_metrics=[(ch,live.filter(channel=ch,status__in=["accepted","delivered"]).count()) for ch in REQUIRED],
        delivery_rate=f"{100*delivered/accepted:.1f}%" if accepted else "No accepted messages",failure_rate=f"{100*failed/(accepted+failed):.1f}%" if accepted+failed else "No final outcomes",
        popular=wanted.most_common(5),budgets=[("Under ₹30,000",subs.filter(maximum__lt=30000).count()),("₹30,000–₹69,999",subs.filter(maximum__gte=30000,maximum__lt=70000).count()),("₹70,000+",subs.filter(maximum__gte=70000).count())],sales=attributed.count(),revenue=attributed.aggregate(s=Sum("total"))["s"] or 0,config=cfg)
    return render(request,"admin/automation.html",context)

@require_POST
def enrollment(request):
    sub=Subscription.objects.filter(user=request.user).first() if request.user.is_authenticated else None
    if not sub and request.session.get("guest_subscription"):sub=Subscription.objects.filter(user__isnull=True,token=request.session["guest_subscription"]).first()
    if not sub:return JsonResponse({"error":"Save your preferences first."},status=400)
    try:
        data=json.loads(request.body)
        if data=={"remove":True}:
            PushBrowser.objects.filter(subscriber=sub).delete()
            sub.push_alerts=False;sub.save()
            return JsonResponse({"saved":False})
        if not sub.consent or not sub.push_alerts:raise ValueError("Save consent and enable web push first.")
        info=validate_browser(data)
        PushBrowser.objects.update_or_create(subscriber=sub,defaults=info)
        return JsonResponse({"saved":True})
    except (ValueError,TypeError,IntegrityError):return JsonResponse({"error":"Could not enroll this browser. Confirm your preferences and browser support."},status=400)

def sw(request):
    return HttpResponse((Path(__file__).parent/"static/market/push-sw.js").read_bytes(),content_type="text/javascript")

@csrf_exempt
def meta_status(request):
    if request.method=="GET":
        verify=os.getenv("ALERT_META_VERIFY_TOKEN","")
        if verify and request.GET.get("hub.mode")=="subscribe" and hmac.compare_digest(verify,request.GET.get("hub.verify_token","")):
            return HttpResponse(request.GET.get("hub.challenge",""),content_type="text/plain")
        return HttpResponse(status=403)
    secret=os.getenv("ALERT_META_APP_SECRET","")
    if request.method!="POST" or not secret:return HttpResponse(status=403)
    signature="sha256="+hmac.new(secret.encode(),request.body,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature,request.headers.get("X-Hub-Signature-256","")):return HttpResponse(status=403)
    try:
        for entry in json.loads(request.body)["entry"]:
            for change in entry.get("changes",[]):
                value=change.get("value",{})
                if value.get("metadata",{}).get("phone_number_id")!=os.getenv("ALERT_META_PHONE_ID"):continue
                for item in value.get("statuses",[]):
                    if not item.get("id"):continue
                    jobs=Delivery.objects.filter(mode="live",channel="whatsapp",provider_id=item["id"],status="accepted")
                    if item["status"] in ("delivered","read"):jobs.update(status="delivered",delivered_at=timezone.now(),updated=timezone.now())
                    elif item["status"]=="failed":jobs.update(status="failed",last_error="Provider reported delivery failure.",updated=timezone.now())
    except (TypeError,KeyError,ValueError,AttributeError):return HttpResponse(status=400)
    return HttpResponse(status=200)


@csrf_exempt
def email_status(request):
    secret=os.getenv("ALERT_RESEND_WEBHOOK_SECRET","")
    if request.method!="POST" or not secret:return HttpResponse(status=403)
    try:
        ident=request.headers["svix-id"]
        stamp=request.headers["svix-timestamp"]
        if abs(time.time()-int(stamp))>300:return HttpResponse(status=403)
        key=base64.b64decode(secret.removeprefix("whsec_"),validate=True)
        signed=ident.encode()+b"."+stamp.encode()+b"."+request.body
        expected=base64.b64encode(hmac.new(key,signed,hashlib.sha256).digest()).decode()
        valid=any(hmac.compare_digest(sig[3:],expected) for sig in request.headers["svix-signature"].split() if sig.startswith("v1,"))
        if not valid:return HttpResponse(status=403)
        event=json.loads(request.body)
        provider_id=event["data"]["email_id"]
        if not provider_id:return HttpResponse(status=400)
        rows=Delivery.objects.filter(mode="live",channel="email",provider_id=provider_id,status="accepted")
        notices=OrderNotice.objects.filter(mode="live",provider_id=provider_id,dispatch="accepted")
        if event["type"]=="email.delivered":
            rows.update(status="delivered",delivered_at=timezone.now(),updated=timezone.now());notices.update(dispatch="delivered",updated=timezone.now())
        elif event["type"] in ("email.bounced","email.failed","email.suppressed"):
            rows.update(status="failed",last_error="Email provider reported non-delivery.",updated=timezone.now());notices.update(dispatch="failed",updated=timezone.now())
    except (TypeError,ValueError,KeyError):return HttpResponse(status=400)
    return HttpResponse(status=200)
