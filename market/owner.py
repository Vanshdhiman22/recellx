from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import Delivery, Device, StockEvent, Subscription, Order
from .services import eligible, match_event


@require_GET
def desk(request):
    preview = (getattr(settings, "OWNER_LAYOUT_PREVIEW", False) and not request.user.is_authenticated)
    if not preview and not request.user.has_perm("market.view_device"):
        raise PermissionDenied
    inventory = Device.objects.order_by("-created", "unit").prefetch_related("photos")
    if preview:
        inventory = inventory.filter(demo=True, published=True)
    whole_inventory = inventory
    query = request.GET.get("q", "").strip()[:100]
    if query:
        inventory = inventory.filter(Q(model__icontains=query) | Q(unit__icontains=query) | Q(brand__icontains=query))
    page = Paginator(inventory, 12).get_page(request.GET.get("page"))
    subscribers = [] if preview else list(Subscription.objects.filter(consent=True).select_related("user"))
    rows = []
    for phone in page:
        if preview:
            rows.append({"phone": phone, "audience": 0, "counts": []})
            continue
        event = phone.stockevent_set.order_by("-pk").first()
        audience = [s for s in subscribers if eligible(phone, s) and any((s.email_alerts, s.whatsapp_alerts, s.push_alerts))]
        counts = Delivery.objects.filter(event=event).values("status").annotate(n=Count("pk")) if event else []
        rows.append({"phone": phone, "event": event, "audience": len(audience), "counts": counts})
    summary = {"available": whole_inventory.filter(published=True,state="available").count(),
               "drafts": whole_inventory.filter(published=False).count(),
               "subscribers": len(subscribers) if request.user.has_perm("market.view_subscription") else None,
               "orders": Order.objects.count() if request.user.has_perm("market.view_order") else None}
    return render(request, "owner_desk.html", {**admin.site.each_context(request), "preview": preview, "summary": summary, "rows": rows, "page": page, "query": query, "mode": settings.ALERT_MODE})


@require_POST
@transaction.atomic
def notify(request, unit):
    if not request.user.has_perms(("market.view_device", "market.change_delivery")):
        raise PermissionDenied
    phone = get_object_or_404(Device.objects.select_for_update(), pk=unit)
    event = StockEvent.objects.select_for_update().filter(device=phone).order_by("-pk").first()
    if not phone.published or phone.state != "available":
        messages.warning(request, "Only published, available stock can be announced.")
    elif request.POST.get("event") != str(event.pk if event else 0):
        messages.info(request, "Stock has changed. Review the current arrival before notifying.")
    elif event and event.notified_at:
        messages.info(request, "This arrival has already been announced.")
    else:
        event = event or StockEvent.objects.create(device=phone, awaiting_owner=True)
        count = match_event(event)
        if count or Delivery.objects.filter(event=event).exists():
            event.awaiting_owner = False
            event.notified_at = timezone.now()
            event.save(update_fields=["awaiting_owner", "notified_at"])
        messages.info(request, f"{count} new channel alerts queued." if count else "No new matching alerts to queue.")
    return redirect(reverse("owner_desk") + "?q=" + phone.pk)


def owner_entry(request):
    if getattr(settings, "OWNER_LAYOUT_PREVIEW", False) and not request.user.is_authenticated:
        return desk(request)
    return admin.site.admin_view(desk)(request)
