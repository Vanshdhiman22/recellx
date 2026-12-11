import uuid
from datetime import timedelta


from django import forms
from django.conf import settings
from django.core.paginator import Paginator
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.http import Http404, FileResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from PIL import Image, ImageOps
from io import BytesIO

from .models import Device, Favourite, StoreLead, TradePhoto
from .views import config, stock

CATEGORIES = {
    "certified": ("Certified refurbished", {"condition":"refurbished","certified":True}),
    "used": ("Pre-owned", {"condition":"second-hand"}),
    "display": ("Demo units", {"packaging":"display"}),
    "open": ("Open box", {"packaging":"open"}),
    "new": ("Brand new / unused", {"condition":"new","packaging":""}),
    "deals": ("Exclusive steal deals", {"steal_deal":True}),
}
BUDGETS = [
    ("Under ₹5,000",0,4999), ("₹5,000–₹10,000",5000,9999),
    ("₹10,000–₹15,000",10000,14999), ("₹15,000–₹20,000",15000,19999),
    ("₹20,000–₹30,000",20000,29999), ("₹30,000+",30000,None),
]
COLLECTIONS = {
    "new": {
        "title": "New phones",
        "filters": {"condition": Device.Condition.NEW, "packaging": ""},
    },
    "refurbished": {
        "title": "Refurbished phones",
        "filters": {"condition": Device.Condition.REFURBISHED},
    },
}


def matching_stock(queryset, params):
    category = params.get("category", "")
    if category in CATEGORIES:
        queryset = queryset.filter(**CATEGORIES[category][1])
    budget = params.get("budget", "")
    for _, low, high in BUDGETS:
        if budget == str(low):
            queryset = queryset.filter(price__gte=low)
            if high is not None:
                queryset = queryset.filter(price__lte=high)
            break
    query = params.get("q", "").strip()[:100]
    for term in query.split()[:8]:
        queryset = queryset.filter(
            Q(model__icontains=term) | Q(brand__icontains=term)
            | Q(colour__icontains=term) | Q(storage__icontains=term)
        )
    return queryset, {"category": category, "budget": budget, "query": query}


def phone_lineup(request):
    units = stock().filter(model__iexact="iPhone 16", condition=Device.Condition.NEW,
                           state="available").order_by("price", "unit")
    return render(request, "phone_lineup.html", {"units": [
        {"unit": d.unit, "name": d.colour, "image": d.cover, "storage": d.storage,
         "price": d.price, "demo": d.demo} for d in units if d.cover
    ]})


def landing(request, template="storefront.html", collection_key=None):
    available = stock().filter(state="available").order_by("price", "unit")
    collection = COLLECTIONS.get(collection_key)
    if collection:
        available = available.filter(**collection["filters"])
    browsing = {}
    if template == "storefront.html":
        if request.GET.get("fragment") == "compare":
            selected = list(dict.fromkeys(request.GET.getlist("compare")))[:3]
            units = available.in_bulk(selected)
            return render(request, "storefront_comparison.html", {
                "comparison": [units[key] for key in selected if key in units],
                "missing_count": len(selected) - len(units),
            })
        params = request.GET.copy()
        if collection:
            params.pop("category", None)
        results, browsing = matching_stock(available, params)
        if collection:
            filters = []
            fields = [("brand", "Brand"), ("storage", "Storage")]
            if collection_key == "refurbished":
                fields.append(("grade", "Condition"))
            for key, label in fields:
                value = params.get(key, "")
                if value:
                    results = results.filter(**{key: value})
                choices = available.order_by(key).values_list(key, flat=True).distinct()
                filters.append((key, label, choices, value))
            page = Paginator(results, 12).get_page(params.get("page"))
            browsing.update(result_count=page.paginator.count, results=page.object_list,
                            result_page=page, collection=collection, collection_filters=filters)
        else:
            browsing.update(result_count=results.count(), results=results[:6])
        if request.user.is_authenticated:
            visible_ids = [unit.pk for unit in browsing["results"]]
            browsing["saved_units"] = set(Favourite.objects.filter(
                user=request.user, device_id__in=visible_ids
            ).values_list("device_id", flat=True))
        if request.GET.get("fragment") == "phones":
            return render(request, "storefront_results.html", browsing)
    picks = []
    for condition in (Device.Condition.USED, Device.Condition.REFURBISHED, Device.Condition.NEW):
        device = available.filter(condition=condition).first()
        if device is not None:
            picks.append(device)
    showcase = []
    if template == "storefront.html" and not collection:
        seen_models = set()
        for market, limit in (("refurbished", 2), ("new", 5)):
            matching = available.filter(**COLLECTIONS[market]["filters"])
            for unit in matching.order_by("-featured", "demo", "price", "unit")[:80]:
                model_key = (unit.brand.casefold(), unit.model.casefold())
                cover = unit.cover
                if cover and model_key not in seen_models:
                    showcase.append({"phone": unit, "cover": cover})
                    seen_models.add(model_key)
                if len(showcase) == limit:
                    break
    return render(request, template, {
        "showcase": showcase,
        "showcase_position": (len(showcase) + 1) // 2,
        "collection_key": collection_key,
        "browse_url": reverse("phones_" + collection_key) if collection_key else reverse("home"),
        "picks": picks,
        "categories": CATEGORIES.items(),
        "budgets": [(str(low), label) for label, low, _ in BUDGETS],
        "cfg": config(),
        **browsing,
    })


def discover(request):
    available, browsing = matching_stock(
        stock().filter(state="available").order_by("price", "unit"), request.GET
    )
    filters=[]
    for key,label in (("brand","Brand"),("model","Model"),("storage","Storage"),("grade","Condition grade")):
        options=Device.objects.filter(published=True,state="available").order_by(key).values_list(key,flat=True).distinct()
        selected=request.GET.get(key,"")
        filters.append((key,label,options,selected))
        if selected: available=available.filter(**{key:selected})
    compare_ids=list(dict.fromkeys(request.GET.getlist("compare")))[:3]
    comparison=stock().filter(pk__in=compare_ids)
    return render(request,"discover.html",dict(comparison=comparison,phones=available,categories=CATEGORIES.items(),
        budgets=[(str(low),label) for label,low,_ in BUDGETS],filters=filters, **browsing,
        cfg=config(), exchange=request.GET.get("intent")=="exchange"))


class EnquiryForm(forms.ModelForm):
    slot=forms.ChoiceField(required=False,choices=[("","Select a preferred time"),("morning","Morning"),("afternoon","Afternoon"),("evening","Evening")])
    consent=forms.BooleanField(label="ReCellX may contact me on WhatsApp about this request.")
    photo=forms.ImageField(required=False,label="Photo of your phone (optional)")
    class Meta:
        model=StoreLead
        fields=("name","whatsapp","visit_date","slot","note","consent")
        widgets={"visit_date":forms.DateInput(attrs={"type":"date"}),"note":forms.Textarea(attrs={"rows":2})}
        labels={"whatsapp":"WhatsApp number with country code","visit_date":"Preferred visit date","slot":"Preferred time"}

    def clean_visit_date(self):
        day=self.cleaned_data["visit_date"]
        if day and day<timezone.localdate():raise forms.ValidationError("Choose today or a future date.")
        return day

    def clean_photo(self):
        file=self.cleaned_data.get("photo")
        if not file:return None
        if file.size>8*1024*1024:raise forms.ValidationError("Choose an image under 8 MB.")
        with Image.open(file) as im:
            if im.width*im.height>16000000:raise forms.ValidationError("Choose a smaller photo.")
            image=ImageOps.exif_transpose(im).convert("RGB")
            image.thumbnail((1600,1600))
            output=BytesIO()
            image.save(output,"WEBP",quality=85)
        return ContentFile(output.getvalue(),name="inspection.webp")


@require_http_methods(["GET","POST"])
def enquiry(request,kind):
    if kind not in dict(StoreLead.KINDS):raise Http404
    unit=request.GET.get("unit")
    phone=get_object_or_404(stock(),pk=unit) if unit else None
    if kind=="reservation" and not phone:raise Http404
    form=EnquiryForm(request.POST or None,request.FILES or None)
    if request.method=="GET":request.session["lead_form_key"]=str(uuid.uuid4())
    if kind not in ("exchange","sell"):form.fields.pop("photo")
    if kind in ("visit","reservation"):
        for field in ("visit_date","slot"):form.fields[field].required=True
    demo=settings.PUBLIC_DEMO
    from .reservation import payments_enabled, create_link
    live=payments_enabled() and not demo and phone is not None and not phone.demo
    token=min(settings.RESERVATION_TOKEN,phone.price) if phone else 0
    if demo and request.method=="POST" and kind=="reservation":
        until=timezone.now()+timedelta(minutes=settings.RESERVATION_MINUTES)
        with transaction.atomic():
            if Device.objects.filter(pk=phone.pk,published=True,state="available",demo=True).update(state="reserved",hold_until=until):
                lead=StoreLead.objects.create(kind=kind,device=phone,name="Demo visitor",agreed_price=phone.price,
                    token_amount=token,hold_expires=until)
                request.session["store_receipt"]=str(lead.pk)
                return redirect("store_receipt")
        form.add_error(None,"This unit is unavailable.")
    if demo and request.method=="POST" and kind!="reservation":
        lead=StoreLead.objects.create(kind=kind,device=phone,name="Demo visitor",valuation=request.session.get("last_store_quote",{}) if kind in ("sell","exchange") else {})
        request.session["store_receipt"]=str(lead.pk)
        return redirect("store_receipt")
    if request.method=="POST" and not demo and form.is_valid():
        lead=form.save(commit=False)
        lead.kind,lead.device=kind,phone
        if request.POST.get("form_key")!=request.session.get("lead_form_key") or not request.session.get("lead_form_key"):
            form.add_error(None,"Reopen the request form to submit it.")
        with transaction.atomic():
            if form.is_valid() and kind=="reservation":
                until=timezone.now()+timedelta(minutes=settings.RESERVATION_MINUTES)
                if not Device.objects.filter(pk=phone.pk,published=True,state="available",price=phone.price).update(state="reserved",hold_until=until):
                    form.add_error(None,"This unit has already been reserved, sold or repriced. Refresh the listing.")
                else:
                    lead.payment_state="pending" if live else "demo"
                    lead.confirmation="none" if live else "queued"
                    lead.agreed_price,lead.token_amount,lead.hold_expires=phone.price,token,until
            if form.is_valid():
                if kind in ("exchange","sell"):lead.valuation=request.session.get("last_store_quote",{})
                lead.save()
                if form.cleaned_data.get("photo"):TradePhoto.objects.create(lead=lead,image=form.cleaned_data["photo"])
                request.session["store_receipt"]=str(lead.pk)
                request.session.pop("lead_form_key",None)
        if lead.pk and request.session.get("store_receipt")==str(lead.pk):
            if kind=="reservation" and live:
                url=create_link(lead)
                if url:return redirect(url)
            return redirect("store_receipt")
    return render(request,"store_enquiry.html",dict(form=form,phone=phone,kind=kind,token=token,
        balance=phone.price-token if phone else 0,demo=demo,live=live,terms=settings.RESERVATION_TERMS,minutes=settings.RESERVATION_MINUTES,cfg=config()))


def receipt(request):
    lead=get_object_or_404(StoreLead,pk=request.session.get("store_receipt"))
    return render(request,"store_receipt.html",{"lead":lead,"cfg":config()})

def lead_photo(request,pk):
    if not request.user.has_perm("market.view_storelead"):return HttpResponseForbidden()
    photo=get_object_or_404(TradePhoto,pk=pk)
    return FileResponse(photo.image.open("rb"),content_type="image/webp")
