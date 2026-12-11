from django import forms
from django.contrib import admin, messages
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .models import Favourite, Order, PaymentReceipt, Subscription


def context(request, **values):
    return {**admin.site.each_context(request), **values}


@require_GET
def customers(request):
    if not request.user.has_perms(("auth.view_user","market.view_subscription","market.view_order","market.view_favourite")):
        raise PermissionDenied
    query = request.GET.get("q","").strip().casefold()
    rows = []
    subscriptions = list(Subscription.objects.select_related("user"))
    by_user = {s.user_id:s for s in subscriptions if s.user_id}
    def add(user, sub, favourites, orders):
        name = (user.get_full_name() or user.username) if user else sub.name
        email = (user.email if user else "") or (sub.email if sub else "")
        if query and query not in f"{name} {email}".casefold():
            return
        # Counts represent explicit customer actions, never inferred browsing activity.
        interested = bool(sub and sub.consent)
        score = int(bool(favourites)) + int(interested)
        rows.append(dict(name=name,email=email,sub=sub,favourites=favourites,orders=orders,
                         tier=("Both signals" if score==2 else "Saved phones" if favourites else "Stock alerts" if interested else "No active signals"),score=score))
    for user in User.objects.filter(is_staff=False).prefetch_related("favourite_set__device","order_set"):
        add(user,by_user.get(user.pk),list(user.favourite_set.all()),list(user.order_set.all()))
    for sub in subscriptions:
        if not sub.user_id:
            add(None,sub,[],[])
    rows.sort(key=lambda row:(-row["score"],row["name"].casefold()))
    return render(request,"owner_customers.html",context(request,records=rows,query=request.GET.get("q","")))


class ReceiptForm(forms.ModelForm):
    class Meta:
        model=PaymentReceipt
        fields=("amount","method","reference")


@require_http_methods(["GET","POST"])
def payments(request):
    if not request.user.has_perm("market.view_order"):
        raise PermissionDenied
    form=ReceiptForm(request.POST or None)
    if request.method=="POST":
        if not request.user.has_perms(("market.change_order","market.add_paymentreceipt")):
            raise PermissionDenied
        if form.is_valid():
            with transaction.atomic():
                order=get_object_or_404(Order.objects.select_for_update(),pk=request.POST.get("order"))
                paid=order.receipts.aggregate(total=Sum("amount"))["total"] or 0
                if order.payment=="received" or form.cleaned_data["amount"]>order.total-paid:
                    form.add_error("amount","Enter an amount within the outstanding balance.")
                elif order.receipts.filter(reference=form.cleaned_data["reference"]).exists():
                    form.add_error("reference","That receipt reference is already recorded for this order.")
                else:
                    receipt=form.save(commit=False)
                    receipt.order=order
                    receipt.recorded_by=request.user
                    receipt.save()
                    if paid+receipt.amount==order.total:
                        order.payment="received"
                        order.save(update_fields=["payment"])
                    messages.success(request,"Payment entry recorded.")
                    return redirect("owner_payments")
    orders=list(Order.objects.select_related("user").prefetch_related("lines","receipts__recorded_by").order_by("-created"))
    for order in orders:
        order.paid=sum(r.amount for r in order.receipts.all())
        if order.payment=="received":order.paid=order.total
        order.balance=order.total-order.paid
    return render(request,"owner_payments.html",context(request,orders=orders,form=form,
                  collected=sum(o.paid for o in orders),outstanding=sum(o.balance for o in orders)))
