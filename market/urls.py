from django.urls import path,re_path
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.conf import settings
from django.views.static import serve
from django.contrib.staticfiles.views import serve as staticfile
from . import views as v, alert_views, owner, erp, discovery, reservation
urlpatterns=[
 path("admin/lead-photo/<int:pk>/",admin.site.admin_view(discovery.lead_photo),name="lead_photo"),
 path("payments/reservation/webhook/",reservation.webhook),
 path("admin/owner/customers/",admin.site.admin_view(erp.customers),name="owner_customers"),
 path("admin/owner/payments/",admin.site.admin_view(erp.payments),name="owner_payments"),
 path("admin/owner/",owner.owner_entry,name="owner_desk"),
 path("admin/owner/<slug:unit>/notify/",admin.site.admin_view(owner.notify),name="owner_notify"),
 path("studio/",serve,{"document_root":settings.BASE_DIR/"studio/out","path":"index.html"}),
 re_path(r"^studio/_next/static/(?P<path>.+)$",serve,{"document_root":settings.BASE_DIR/"studio/out/_next/static"}),
 path("api/studio/",v.studio_data),
 path("admin/automation/",admin.site.admin_view(alert_views.dashboard),name="stock_automation"),
 path("api/push-enrollment/",alert_views.enrollment),path("stock-alert-worker.js",alert_views.sw),path("integrations/meta/status/",alert_views.meta_status),path("integrations/email/status/",alert_views.email_status),
 path("",discovery.landing,name="home"),path("buy/",discovery.discover,name="discover"),path("showroom/",v.home),path("store/request/<slug:kind>/",discovery.enquiry,name="store_enquiry"),path("store/receipt/",discovery.receipt,name="store_receipt"),path("catalog/",v.catalog,name="catalog"),
 path("landing-classic/",discovery.landing,{"template":"landing.html"},name="landing_classic"),
 path("landing-next/",discovery.landing,{"template":"landing_next.html"},name="landing_next"),
 path("new-phones/",discovery.landing,{"collection_key":"new"},name="phones_new"),
 path("refurbished-phones/",discovery.landing,{"collection_key":"refurbished"},name="phones_refurbished"),
 path("lineup/",discovery.phone_lineup,name="phone_lineup"),
 path("find-my-phone/",v.phone_finder,name="phone_finder"),
 path("second-hand/",v.phone_guide,name="used_showroom"),
 path("phone-guide/",v.phone_guide,name="phone_guide"),
 re_path(r"^showroom-assets/(?P<path>[\w.-]+\.js)$",serve,{"document_root":settings.BASE_DIR/"studio/showroom-dist"},name="showroom_asset"),
 path("catalog/second-hand/",v.catalog,{"condition":"second-hand"},name="catalog_used"),
 path("catalog/refurbished/",v.catalog,{"condition":"refurbished"},name="catalog_refurbished"),
 path("phones/<slug:unit>/",v.detail,name="detail"),
 path("inspect/<slug:model>/",v.inspect_phone,name="inspect_phone"),
 path("api/availability",v.availability),path("orders/<uuid:key>/stop-email/",v.stop_order_email),path("account/",v.account),path("login/",v.signin),path("register/",v.signin,{"register":True}),path("logout/",LogoutView.as_view()),
 path("stock-alerts/",v.preferences),path("preferences/",v.preferences),path("preferences/<uuid:token>/",v.preferences),path("unsubscribe/<uuid:token>/",v.unsubscribe),path("favourite/<slug:unit>/",v.favourite),
 path("cart/",v.cart),path("cart/add/<slug:unit>/",v.add_cart,name="add_cart"),path("cart/remove/<slug:unit>/",v.remove),path("cart/hold/",v.hold),path("checkout/",v.place),path("admin/",admin.site.urls),
 path("api/requests/<uuid:ident>",v.pickup_receipt),path("sell",v.sell),path("sell/",v.sell),path("api/quote",v.trade),path("api/requests",v.trade,{"submit":True}),
 path("sell.js",serve,{"document_root":settings.BASE_DIR,"path":"sell.js"}),
 re_path(r"^images/(?P<path>[\w.-]+\.webp)$",serve,{"document_root":settings.BASE_DIR/"images"}),
 re_path(r"^uploads/(?P<path>devices/videos/[a-f0-9]{32}\.(?:mp4|webm))$",serve,{"document_root":settings.MEDIA_ROOT}),
 re_path(r"^uploads/(?P<path>devices/[\w/.-]+\.webp)$",serve,{"document_root":settings.MEDIA_ROOT}),
 re_path(r"^static/(?P<path>.*)$",staticfile,{"insecure":True})]

