from django.contrib.auth.models import User, Permission
from django.db import transaction
from django.http import HttpResponseForbidden
from .models import Device, Favourite, Order, OrderLine, PaymentReceipt, Subscription


class TrainingOperator:
    """Installed only by the isolated loopback training launcher."""
    def __init__(self,get_response):
        self.get_response=get_response

    def __call__(self, request):
        if request.get_host() != "127.0.0.1:8874" or request.META.get("REMOTE_ADDR")!="127.0.0.1":
            return HttpResponseForbidden()
        request.owner_training=True
        request.user=User.objects.get(username="training-operator")
        return self.get_response(request)


@transaction.atomic
def seed():
    operator,new=User.objects.get_or_create(username="training-operator", defaults={"is_staff": True,"first_name":"Demo operator"})
    if not new:
        operator.user_permissions.add(*Permission.objects.filter(content_type__app_label="market",codename__in=["view_storelead","change_storelead","view_tradephoto"]))
        return
    operator.set_unusable_password()
    operator.save()
    codes=["view_storelead","change_storelead","view_tradephoto","view_device","add_device","change_device","add_photo","change_photo","view_photo","delete_photo","view_subscription",
           "view_order","change_order","view_orderline","view_delivery","change_delivery","view_favourite","view_paymentreceipt","add_paymentreceipt"]
    operator.user_permissions.set(list(Permission.objects.filter(content_type__app_label="market",codename__in=codes))+
                                  list(Permission.objects.filter(content_type__app_label="auth",codename="view_user")))
    for username,first,last,brand in [("demo-riya","Riya","Shah","Apple"),("demo-kabir","Kabir","Rao","Samsung")]:
        u=User.objects.create_user(username, email=username+"@example.test",first_name=first,last_name=last)
        Subscription.objects.create(user=u,name=u.get_full_name(),email=u.email,brands=brand,consent=True,email_alerts=True)
        if brand=="Apple":
            Favourite.objects.create(user=u,device=Device.objects.filter(brand=brand).first())
    customer=User.objects.get(username="demo-kabir")
    template=Device.objects.filter(brand="Samsung").first()
    template.pk="TRAINING-ORDER-UNIT";template.demo=True;template.state="sold";template.published=False
    template.save(force_insert=True)
    order=Order.objects.create(user=customer,total=template.price,fingerprint="training-sale",status="Confirmed")
    OrderLine.objects.create(order=order,device=template,title=template.model,total=order.total,kit=False,warranty=False)
    PaymentReceipt.objects.create(order=order,amount=1000,method="upi",reference="DEMO-DEPOSIT-01",recorded_by=operator)
