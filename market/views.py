import os
import json
import uuid
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.core import signing
from django.db.models import Q
from django.http import Http404, HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404,redirect,render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.text import slugify
from django.utils.numberformat import format as format_number
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.core.cache import cache
from .forms import Signup,Profile,Preferences
from .models import Device,StoreSettings,Review,Order,Favourite,Subscription,Delivery
from .services import checkout,Unavailable,expire_holds,reserve_cart
from .services import EXTENDED_COVER_PRICE, KIT_PRICE, purchase_total
from .manufacturer import INDIA_LIST_PRICES, gallery, photo_for, unit_gallery
from .recommendations import PhoneFinderForm, recommend
import tradein as legacy

def stock():
    expire_holds()
    return Device.objects.filter(published=True).prefetch_related("photos")
def config():return StoreSettings.objects.first() or StoreSettings()
def json_script_value(obj):return json.dumps(obj,ensure_ascii=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
def home(r):
    inventory = stock()
    new_phones = inventory.filter(condition=Device.Condition.NEW, state="available")
    refurbished = inventory.filter(condition=Device.Condition.REFURBISHED, state="available")
    apple_gallery = [phone for phone in gallery() if phone["model"].startswith("iPhone")]
    finishes = {phone["model"]: phone["colours"] for phone in apple_gallery}
    stock_prices = {}
    for phone in new_phones.order_by("price", "unit"):
        stock_prices.setdefault((phone.model, phone.colour.casefold()), {
            "price": phone.price,
            "unit": phone.pk,
            "buy_url": reverse("add_cart", args=[phone.pk]),
            "demo": phone.demo,
        })
    priced_gallery = []
    for phone in apple_gallery:
        inspect_url = reverse("inspect_phone", args=[slugify(phone["model"])])
        colours = []
        for colour in phone["colours"]:
            listing = stock_prices.get((phone["model"], colour["name"].casefold()))
            selection = {"colour": slugify(colour["name"])}
            if listing:
                selection["unit"] = listing["unit"]
            colours.append({
                **colour, "listing": listing, "inspect_url": inspect_url + "?" + urlencode(selection),
            })
        colours.sort(key=lambda colour: colour["listing"] is None)
        priced_gallery.append({**phone, "colours": colours})
    featured_models = {}
    for unit in new_phones.order_by("price", "unit"):
        featured_models.setdefault(unit.model, unit)
    showroom = [
        dict(unit=p.pk, name=p.model, type=p.brand, f=p.storage, price=p.price,
             desc=p.wear, chips=[p.colour, p.storage], cover=p.cover, demo=p.demo,
             list_price=INDIA_LIST_PRICES.get((p.model, p.storage)),
             finishes=[{"name": c["name"], "image": c["image"]} for c in finishes.get(p.model, [])],
             year="New", scale=1, col=0, acc=[])
        for p in list(featured_models.values())[:8]
    ]
    manufacturer_models = {phone["model"]: phone for phone in gallery()}
    guide_phones = []
    for topic, model in [
        ("storage", "iPhone 18 Pro"),
        ("display", "Galaxy S26 Ultra"),
        ("accessories", "iPhone 16"),
    ]:
        unit = featured_models.get(model)
        official = manufacturer_models[model]["colours"]
        finish = next((colour for colour in official if unit and colour["name"] == unit.colour), official[0])
        selection = {"colour": slugify(finish["name"])}
        if unit and unit.colour == finish["name"]:
            selection["unit"] = unit.pk
        guide_phones.append({
            "topic": topic,
            "model": model,
            "finish": finish,
            "url": reverse("inspect_phone", args=[slugify(model)]) + "?" + urlencode(selection),
        })
    extra = render_to_string("new_phone_extras.html", {
        "gallery": priced_gallery,
        "guide_phones": guide_phones,
        "lowest_refurbished": refurbished.order_by("price").first(),
    }, request=r)
    sections = render_to_string("sections.html", {
        "arrivals": new_phones[:3], "available": new_phones,
        "featured": new_phones.filter(featured=True), "sold": inventory.filter(
            condition=Device.Condition.NEW, state="sold").order_by("-sold_at")[:6],
        "brands": new_phones.order_by("brand").values_list("brand", flat=True).distinct(),
        "reviews": Review.objects.filter(published=True)[:5], "cfg": config(),
        "new_showroom": True,
    }, request=r)
    html = (settings.BASE_DIR / "home.html").read_text("utf8")
    html = html.replace("__CATALOG__", json_script_value(showroom))
    html = html.replace("<!--NEW_PHONE_EXTRAS-->", extra).replace("<!--MARKET_SECTIONS-->", sections)
    html = html.replace("<!--PHONE_GUIDE-->", "").replace('<a href="#bench">Phone guide</a>', "", 1)
    html = html.replace('<a href="/catalog/">Buy</a><a href="/sell">Sell</a>', '<a class="sell-highlight" href="/sell">Sell phone</a>', 1)
    html = html.replace('<a class="pill blue" href="/sell">Sell your phone</a>', "", 1)
    html = html.replace("Find your next pre-owned phone.", "Explore new phones.")
    html = html.replace("PRE-OWNED PHONES · INDIA", "PHONE SHOP · INDIA")
    journey = render_to_string("showroom_journeys.html", request=r)
    html = html.replace('<a class="shop-all" href="/catalog/">Shop all phones ↗</a>', journey, 1)
    html = html.replace("</main>", render_to_string("store_location.html", {"cfg": config()}, request=r) + "</main>", 1)
    html = html.replace("Explore second-hand phones, try a demo order and estimate the value of your old phone.",
                        "Explore new phones, compare original iPhone colours and shop refurbished devices.")
    return HttpResponse(html)

def inspect_phone(r, model):
    product = next((item for item in gallery() if slugify(item["model"]) == model), None)
    if product is None:
        raise Http404

    units = stock().filter(model=product["model"], condition=Device.Condition.NEW,
                           state="available").order_by("price", "unit")
    by_colour = {}
    for unit in units:
        by_colour.setdefault(unit.colour.casefold(), {}).setdefault(unit.storage, unit)

    colours = []
    for finish in product["colours"]:
        key = slugify(finish["name"])
        colours.append({
            **finish, "key": key, "query": urlencode({"colour": key}),
            "units": by_colour.get(finish["name"].casefold(), {}).values(),
        })
    selected = next((colour for colour in colours if colour["key"] == r.GET.get("colour")), None)
    if selected is None:
        selected = next((colour for colour in colours if colour["units"]), colours[0])
    available_units = list(selected["units"])
    chosen = next((unit for unit in available_units if unit.pk == r.GET.get("unit")),
                  available_units[0] if available_units else None)
    variants = [
        {"unit": unit, "query": urlencode({"colour": selected["key"], "unit": unit.pk})}
        for unit in available_units
    ]
    return render(r, "inspect_phone.html", {
        "product": product, "colours": colours, "selected": selected,
        "chosen": chosen, "variants": variants, "kit_price": KIT_PRICE,
        "cover_price": EXTENDED_COVER_PRICE,
        "alert_query": urlencode({"brand": "Apple" if product["model"].startswith("iPhone") else "Samsung",
                                  "model": product["model"]}),
    })

def phone_guide(r):
    used_stock = stock().filter(condition=Device.Condition.USED)
    available = used_stock.filter(state="available")
    phones = [
        phone for phone in available.order_by("unit")
        if phone.cover
    ][:6]
    showroom=[dict(name=p.model,type=p.brand,year="Second-hand",f=p.storage,price=p.price,desc=p.wear,chips=[p.grade+" condition",f"{p.battery}% battery",p.storage],scale=1,col=0,acc=[],unit=p.pk,cover=p.cover,demo=p.demo) for p in phones]
    fragment = render_to_string("sections.html", {
        "arrivals": available[:3], "available": available,
        "featured": available.filter(featured=True),
        "sold": used_stock.filter(state="sold").order_by("-sold_at")[:6],
        "brands": used_stock.order_by("brand").values_list("brand", flat=True).distinct(),
        "reviews": Review.objects.filter(published=True)[:5], "cfg": config(),
        "brand_catalog": reverse("catalog_used"),
    }, request=r)
    html=(settings.BASE_DIR/"home.html").read_text("utf8").replace("__CATALOG__",json_script_value(showroom)).replace("<!--MARKET_SECTIONS-->",fragment)
    html = html.replace("<!--PHONE_GUIDE-->", render_to_string("used_phone_guide.html", request=r))
    html = html.replace("ReCellx — Apple &amp; Samsung phones", "ReCellx — Second-hand phones")
    html = html.replace("Find your next pre-owned phone.", "Explore second-hand phones.")
    html = html.replace('href="/catalog/"', 'href="/catalog/second-hand/"')
    html = html.replace('Shop all phones ↗</a>', 'Shop second-hand phones ↗</a>')
    if not phones:
        html=html.replace('<main>','<main><section class="empty-stock" style="margin:100px 5vw 0"><h1>Explore second-hand phones</h1><a class="pill blue" href="/catalog/second-hand/">Browse used listings</a></section>',1)
    return HttpResponse(html)
def phone_finder(r):
    form = PhoneFinderForm(r.GET or None, initial={"priority": "value"})
    matches = recommend(stock().filter(state="available"), form.cleaned_data) if form.is_valid() else []
    return render(r, "phone_finder.html", {"form": form, "matches": matches, "quiz_fields": [form[name] for name in ("priority", "brand", "condition")]})


def catalog(r,condition=Device.Condition.NEW):
    category=Device.Condition(condition)
    all_inventory = stock()
    inventory=all_inventory.filter(condition=category)
    q=inventory
    if category == Device.Condition.REFURBISHED and not r.GET.get("state"):
        q=q.filter(state="available")
    term=r.GET.get("q","")[:100]
    if term:q=q.filter(Q(model__icontains=term)|Q(unit__icontains=term)|Q(brand__icontains=term))
    for f in ["brand","storage","grade","colour","state"]:
        if r.GET.get(f):q=q.filter(**{f:r.GET[f]})
    if r.GET.get("foldable") == "1":
        q=q.filter(Q(model__icontains="Fold") | Q(model__icontains="Flip"))
    error=""
    for key,field in [("min","price__gte"),("max","price__lte"),("battery","battery__gte")]:
        if r.GET.get(key):
            try:
                v=int(r.GET[key])
                if not 0<=v<=100000000:raise ValueError()
                q=q.filter(**{field:v})
            except ValueError:q=q.none();error="Use a non-negative number within range."
    sort = r.GET.get("sort") or ("low" if category == Device.Condition.REFURBISHED else "recent")
    q = q.order_by({"low": "price", "high": "-price"}.get(sort, "-created"), "unit")
    fields=[("brand","Brand"),("storage","Storage"),("colour","Colour")]
    if category != Device.Condition.NEW:
        fields.append(("grade","Cosmetic grade"))
    filters=[(f,label,[(x,x) for x in inventory.order_by(f).values_list(f,flat=True).distinct()],r.GET.get(f)) for f,label in fields]
    filters.append(("state","Availability",Device.STATES,r.GET.get("state")))
    quick_categories = []
    favourite_brands = []
    if category == Device.Condition.REFURBISHED:
        path = reverse("catalog_refurbished")
        available = list(inventory.filter(state="available").order_by("price", "unit"))
        lowest_by_brand = {}
        for phone in available:
            lowest_by_brand.setdefault(phone.brand, phone)
        for brand, phone in sorted(lowest_by_brand.items()):
            selection = urlencode({"brand": brand, "state": "available", "sort": "low"})
            favourite_brands.append({
                "name": brand,
                "image": phone.cover,
                "price": format_number(phone.price, ".", grouping=(3, 2, 0), thousand_sep=",", force_grouping=True),
                "condition": phone.get_condition_display(),
                "url": path + "?" + selection + "#catalog-results",
            })
        galaxy = next((phone for phone in available if phone.brand == "Samsung"), None)
        foldable = next((phone for phone in available if any(
            kind in phone.model.lower() for kind in ("fold", "flip")
        )), None)
        available_iphone = lowest_by_brand.get("Apple")
        if available:
            first = available[0]
            alternate = next((p.url for p in list(first.photos.all())[1:] if p.image or (first.demo and p.demo_asset)), "")
            quick_categories.append({"label": "All refurbished", "image": alternate or first.cover, "url": path})
        if galaxy:
            quick_categories.append({
                "label": "Samsung Galaxy", "image": photo_for("Galaxy S26 Ultra", "Cobalt Violet") or galaxy.cover,
                "url": path + "?brand=Samsung&state=available#catalog-results",
            })
        if foldable:
            quick_categories.append({
                "label": "Foldables", "image": foldable.cover,
                "url": path + "?foldable=1&state=available#catalog-results",
            })
        if available_iphone:
            quick_categories.append({
                "label": "iPhones",
                "image": available_iphone.cover,
                "url": path + "?brand=Apple&state=available#catalog-results",
            })
        if available and available[0].price <= 50000:
            quick_categories.append({
                "label": "₹50,000 & under", "graphic": "₹50k",
                "url": path + "?max=50000&state=available#catalog-results",
            })
    results = []
    if category == Device.Condition.NEW:
        manufacturer_models = {phone["model"]: phone for phone in gallery()}
        seen = set()
        for phone in sorted(q, key=lambda unit: unit.state != "available"):
            if phone.model in seen:
                continue
            seen.add(phone.model)
            official = manufacturer_models.get(phone.model)
            if official:
                path = reverse("inspect_phone", args=[slugify(phone.model)])
                query = urlencode({"colour": slugify(phone.colour), "unit": phone.pk})
                colours = [
                    {"name": colour["name"], "key": slugify(colour["name"]),
                     "url": path + "?" + urlencode({"colour": slugify(colour["name"])})}
                    for colour in official["colours"]
                ]
                url = path + "?" + query if phone.state == "available" else reverse("detail", args=[phone.pk])
            else:
                url = reverse("detail", args=[phone.pk])
                colours = []
            results.append({"phone": phone, "url": url, "colours": colours})
    return render(r,"catalog.html",dict(phones=q,filters=filters,error=error,category=category,results=results,sort=sort,show_shortcuts=inventory.filter(state="available").count()>3,quick_categories=quick_categories,favourite_brands=favourite_brands))
def detail(r,unit):
    p=get_object_or_404(stock(),pk=unit)
    if r.GET.get("ref"):
        try:
            job_id=signing.loads(r.GET["ref"],salt="stock-ref",max_age=7*86400)
            if Delivery.objects.filter(pk=job_id,event__device=p).exists():r.session["stock_ref_"+unit]=job_id
        except signing.BadSignature:pass
    official_photo = photo_for(p.model, p.colour) if p.demo and p.condition == Device.Condition.NEW and not any(photo.image for photo in p.photos.all()) else ""
    used_photos = unit_gallery(p)
    foldable = any(term in p.model.casefold() for term in ("fold","flip","duo"))
    angles = (["inner screen","cover screen","hinge"] if foldable else ["front","back"]) + ["wear"]
    uploaded = {photo["angle"] for photo in used_photos if photo.get("image")}
    available = stock().filter(state="available").exclude(pk=unit)
    return render(r, "detail.html", {
        "p": p, "kit_price": KIT_PRICE, "cover_price": EXTENDED_COVER_PRICE,
        "official_photo": official_photo, "used_photos": used_photos,
        "missing_angles": [angle for angle in angles if angle not in uploaded] if p.condition != Device.Condition.NEW else [],
        "variants": available.filter(brand=p.brand, model=p.model, condition=p.condition).order_by("price", "unit")[:8],
        "related": available.filter(condition=p.condition).exclude(model=p.model).order_by("price", "unit")[:3],
        "cfg": config(),
        "saved": r.user.is_authenticated and Favourite.objects.filter(user=r.user, device=p).exists(),
    })
def availability(r):
    response=JsonResponse({p.pk:[p.state,p.price] for p in stock()},safe=False)
    response["Cache-Control"]="no-store"
    return response
def signin(r,register=False):
    if settings.PUBLIC_DEMO:
        dest = r.POST.get("next", "") if r.method == "POST" else r.GET.get("next", "")
        if not url_has_allowed_host_and_scheme(dest, {r.get_host()}, require_https=r.is_secure()):
            dest = "/account/"
        if r.user.is_authenticated:
            return redirect(dest)
        if r.method == "POST":
            user = get_user_model().objects.create_user(username=f"demo-{uuid.uuid4().hex}")
            login(r, user)
            r.session.set_expiry(0)
            return redirect(dest)
        return render(r, "demo_account.html", {"next": dest, "auth": True})
    form=Signup(r.POST or None) if register else AuthenticationForm(r,data=r.POST or None)
    if r.method=="POST":
        key="attempts:"+str(r.META.get("REMOTE_ADDR"))
        if cache.get(key,0)>=30:form.add_error(None,"Please try again in a few minutes.")
        elif form.is_valid():
            user=form.save() if register else form.get_user()
            login(r,user);cache.delete(key)
            dest=r.POST.get("next","")
            return redirect(dest if dest and url_has_allowed_host_and_scheme(dest,{r.get_host()}) else "/account/")
        else:cache.set(key,cache.get(key,0)+1,300)
    return render(r,"form.html",dict(form=form,title="Create account" if register else "Sign in",next=r.GET.get("next",r.POST.get("next","")),auth=True))
@login_required
def account(r):
    if settings.PUBLIC_DEMO and r.method not in ("GET", "HEAD"):
        return HttpResponseNotAllowed(["GET", "HEAD"])
    form=Profile(r.POST or None,instance=r.user)
    if r.method=="POST" and form.is_valid():form.save();messages.success(r,"Profile saved.");return redirect("/account/")
    return render(r,"account.html",dict(auth=True,form=form,orders=Order.objects.filter(user=r.user).prefetch_related("lines").order_by("-created"),saved=stock().filter(favourite__user=r.user),public_demo=settings.PUBLIC_DEMO))
@login_required
@require_POST
def favourite(r,unit):
    p = get_object_or_404(stock(), pk=unit)
    favourites = Favourite.objects.filter(user=r.user, device=p)
    intent = r.POST.get("intent")
    if intent == "save":
        Favourite.objects.get_or_create(user=r.user, device=p)
        saved = True
    elif intent == "remove":
        favourites.delete()
        saved = False
    else:
        item, saved = Favourite.objects.get_or_create(user=r.user, device=p)
        if not saved:
            item.delete()
    if r.headers.get("Accept") == "application/json":
        return JsonResponse({"saved": saved})
    return redirect("detail",unit=unit)
def preferences(r,token=None):
    maximum=r.GET.get("maximum","")
    if not maximum.isascii() or not maximum.isdigit() or len(maximum)>8: maximum=""
    if settings.PUBLIC_DEMO:
        phones=stock().filter(state="available")
        fields=[]
        for key,label in (("brand","Brand"),("model","Model"),("storage","Storage"),("grade","Condition grade")):
            value=r.GET.get(key,"")[:100]
            choices=stock().order_by(key).values_list(key,flat=True).distinct()
            fields.append((key,label,value,choices))
            if value:phones=phones.filter(**{key:value})
        if maximum:phones=phones.filter(price__lte=int(maximum))
        return render(r,"alert_preview.html",dict(fields=fields,maximum=maximum,phones=phones[:5],
            searched=bool(r.GET)),status=200 if r.method=="GET" else 405)
    guest=not r.user.is_authenticated or token is not None
    existing=None
    if token:
        existing=get_object_or_404(Subscription,token=token,user__isnull=True)
        r.session["guest_subscription"]=str(existing.token)
    elif not guest:
        existing=Subscription.objects.filter(user=r.user).first()
    elif r.session.get("guest_subscription"):
        existing=Subscription.objects.filter(user__isnull=True,token=r.session["guest_subscription"]).first()
    initial={"name":(r.user.first_name or r.user.username) if not guest else "","email":r.user.email if not guest else "","brands":r.GET.get("brand","")[:240],"models_wanted":r.GET.get("model","")[:240]}
    if existing:
        initial={}
        for field,param in (("brands","brand"),("models_wanted","model")):
            term=r.GET.get(param,"")[:100]
            values=[v.strip() for v in getattr(existing,field).split(",") if v.strip()]
            if term and term.casefold() not in {v.casefold() for v in values}:initial[field]=", ".join(values+[term])[:240]
    if maximum: initial["maximum"]=int(maximum)
    form=Preferences(r.POST or None,instance=existing,initial=initial)
    if r.method=="POST" and form.is_valid():
        item=form.save(commit=False);item.user=None if guest else r.user;item.email=item.email.strip().lower()
        if not existing and not item.consent:
            form.add_error("consent","Please give consent before subscribing.")
        else:
            try:
                with transaction.atomic():item.save()
            except IntegrityError:
                form.add_error(None,"Use your existing private management link to update an existing subscription.")
            else:
                if guest:r.session["guest_subscription"]=str(item.token)
                messages.success(r,"Stock alert preferences saved.")
                return redirect("/preferences/"+str(item.token)+"/" if guest else "/preferences/")
    return render(r,"form.html",dict(form=form,title="Stock alert preferences",stock_preferences=True,
        note="Choose your interests and channels. "+("Demo mode simulates matches locally." if settings.ALERT_MODE=="demo" else "Alerts depend on channel setup and your consent."),
        sub=existing,pushkey=os.getenv("ALERT_VAPID_PUBLIC","")))
def unsubscribe(r,token):
    sub=get_object_or_404(Subscription,token=token)
    if r.method=="POST":
        sub.consent=False;sub.save();messages.success(r,"Unsubscribed from all stock alerts.");return redirect("/catalog/")
    return render(r,"form.html",dict(title="Unsubscribe from stock alerts",button="Confirm unsubscribe"))
@require_POST
def add_cart(r,unit):
    phone=get_object_or_404(stock(),pk=unit)
    if phone.state!="available":messages.error(r,"This unit is unavailable.");return redirect("detail",unit=unit)
    cart=r.session.get("cart",{});cart[unit]={"unit":unit,"kit":"kit" in r.POST,"warranty":"warranty" in r.POST}
    r.session["cart"]=cart;r.session["checkout_key"]=str(uuid.uuid4())
    if r.POST.get("purchase_intent") == "add":
        messages.success(r, f"{phone.model} added to your cart.")
        return redirect("detail", unit=unit)
    return redirect("/cart/")
@require_POST
def remove(r,unit):
    if r.user.is_authenticated:Device.objects.filter(pk=unit,state="reserved",reserved_by=r.user,hold_until__isnull=False).update(state="available",reserved_by=None,hold_until=None)
    cart=r.session.get("cart",{});cart.pop(unit,None);r.session["cart"]=cart;r.session["checkout_key"]=str(uuid.uuid4());return redirect("/cart/")
def cart(r):
    expire_holds()
    items=r.session.get("cart",{});rows=[];total=0;available=True
    for key,opts in items.items():
        p=Device.objects.filter(pk=key).prefetch_related("photos").first();price=purchase_total(p,opts) if p else 0
        available=available and p and p.published and (p.state=="available" or (p.reserved_by_id is not None and p.reserved_by_id==r.user.pk and p.hold_until))
        rows.append((key,p,opts,price));total+=price
    r.session["review_total"]=total
    return render(r,"cart.html",dict(rows=rows,total=total,available=available,key=r.session.get("checkout_key",""),public_demo=settings.PUBLIC_DEMO))
@login_required
@require_POST
def place(r):
    key=r.POST.get("key","")
    try:key=uuid.UUID(key)
    except ValueError:return HttpResponse("Invalid checkout reference",status=400)
    if str(key)!=r.session.get("checkout_key"):
        if Order.objects.filter(pk=key,user=r.user).exists():return redirect("/account/")
        return HttpResponse("Refresh your cart before checkout.",status=409)
    try:order=checkout(r.user,key,list(r.session.get("cart",{}).values()),expected_total=r.session.get("review_total",-1),email_updates=not settings.PUBLIC_DEMO and r.POST.get("email_updates")=="on")
    except (ValidationError,Unavailable) as e:messages.error(r,str(e));return redirect("/cart/")
    refs=[r.session.pop("stock_ref_"+unit,None) for unit in r.session.get("cart",{})]
    referral=Delivery.objects.filter(pk__in=[v for v in refs if v],mode="live",status__in=["accepted","delivered"]).first()
    if referral:Order.objects.filter(pk=order.pk,referral__isnull=True).update(referral=referral)
    r.session.pop("cart",None);r.session.pop("checkout_key",None)
    messages.success(r,"Demo order confirmed. No payment or shipment.");return redirect("/account/")
def sell(r):
    get_token(r)
    html=(settings.BASE_DIR/"sell.html").read_text("utf8").replace("__CATALOG__",json_script_value(legacy.CATALOG)).replace("__CONFIG__",json_script_value(legacy.CHOICES)).replace("__PUBLIC_DEMO__", json.dumps(getattr(settings, "PUBLIC_DEMO", False)))
    target=stock().filter(pk=r.GET.get("upgrade",""),state="available").first()
    html=html.replace("__UPGRADE__",json_script_value({"unit":target.pk,"model":target.model,"price":target.price} if target else None))
    return HttpResponse(html)
@require_POST
def trade(r,submit=False):
    import sqlite3
    try:
        data=json.loads(r.body)
        if not isinstance(data,dict):raise ValueError("Invalid request.")
        quote=legacy.valuation(data.get("answers") if submit else data)
        if not submit:
            r.session["last_store_quote"]={"answers":data,"quote":quote}
            return JsonResponse(quote)
        ident=str(uuid.UUID(str(data.get("id"))));day=date.fromisoformat(str(data.get("date")))
        if day<=date.today():raise ValueError("Choose a future pickup date.")
        legacy.lookup("slot",data.get("slot"))
        receipt=dict(id=ident,answers=data["answers"],date=day.isoformat(),slot=data["slot"],quote=quote,status="demo pickup saved")
        with sqlite3.connect(legacy.DB) as db:
            db.execute("INSERT OR IGNORE INTO requests VALUES (?,?)",(ident,json.dumps(receipt)))
            saved=json.loads(db.execute("SELECT receipt FROM requests WHERE id=?",(ident,)).fetchone()[0])
        if saved!=receipt:return JsonResponse({"error":"Reference already used."},status=409)
        return JsonResponse(saved)
    except (ValueError,TypeError):return JsonResponse({"error":"Check the submitted phone, condition and pickup options."},status=400)


def pickup_receipt(r,ident):
    import sqlite3
    with sqlite3.connect(legacy.DB) as db:
        row=db.execute("SELECT receipt FROM requests WHERE id=?",(str(ident),)).fetchone()
    if not row:raise Http404
    return JsonResponse(json.loads(row[0]))

def studio_data(r):
    units=stock()
    p=get_object_or_404(units,pk=r.GET["unit"]) if r.GET.get("unit") else units.filter(state="available").first()
    if not p:raise Http404
    return JsonResponse(dict(unit=p.pk,model=p.model,brand=p.brand,colour=p.colour,price=p.price,storage=p.storage,state=p.state,cover=p.cover))

@login_required
@require_POST
def hold(r):
    try:reserve_cart(r.user,list(r.session.get("cart",{})))
    except Unavailable as e:messages.error(r,str(e))
    else:messages.success(r,"Checkout hold active. The expiry time is shown beside each phone.")
    return redirect("/cart/")

@login_required
@require_POST
def stop_order_email(r,key):
    order=get_object_or_404(Order,pk=key,user=r.user)
    Order.objects.filter(pk=key).update(email_updates=False)
    order.notices.filter(dispatch__in=["queued","retry","blocked"]).update(dispatch="cancelled")
    return redirect("/account/")
