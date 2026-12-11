import csv
import io
import uuid
from PIL import Image, ImageOps
from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.http import HttpResponse
from django.db.models import Sum
from .models import Device,Photo,Order,OrderLine,StoreSettings,Subscription,Review
admin.site.site_header="ReCellx · Owner desk"
admin.site.site_title="Owner desk"
admin.site.index_title="Store operations"

def export(name,rows):
    r=HttpResponse(content_type="text/csv; charset=utf-8")
    r["Content-Disposition"]=f'attachment; filename="{name}.csv"'
    writer=csv.writer(r)
    for row in rows:writer.writerow(["'"+str(v) if str(v).lstrip().startswith(("=","+","-","@")) else v for v in row])
    return r
class PhotoForm(forms.ModelForm):
    class Meta:model=Photo;fields=("image","caption","angle")
    def clean_image(self):
        upload=self.cleaned_data.get("image")
        if not upload or not hasattr(upload,"content_type"):return upload
        if upload.size>8*1024*1024:raise forms.ValidationError("Maximum file size is 8 MB.")
        try:
            upload.seek(0)
            with Image.open(upload) as im:
                if im.width*im.height>16000000:raise ValueError()
                im=ImageOps.exif_transpose(im).convert("RGB");im.thumbnail((2000,2000))
                buf=io.BytesIO();im.save(buf,"WEBP",quality=89)
        except (OSError,ValueError,Image.DecompressionBombError):raise forms.ValidationError("Choose a smaller valid photograph.")
        return ContentFile(buf.getvalue(),name=uuid.uuid4().hex+".webp")
from django.forms.models import BaseInlineFormSet
class GalleryFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors) or not self.instance.published:
            return
        valid=[f for f in self.forms if f.cleaned_data and not f.cleaned_data.get("DELETE") and (f.cleaned_data.get("image") or f.instance.demo_asset)]
        if len(valid)<2:
            raise forms.ValidationError("Add at least two device photos before publishing, or save the device as a draft.")
        if not self.instance.demo and any(f.instance.demo_asset and not f.cleaned_data.get("image") for f in valid):
            raise forms.ValidationError("Replace demonstration images with photographs of the actual handset before removing its demo label.")
class Photos(admin.TabularInline):
    model=Photo;form=PhotoForm;formset=GalleryFormSet;extra=2
    verbose_name_plural="Unit photos · upload images, choose angles and add captions"
class DeviceForm(forms.ModelForm):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for field in ("display_test","camera_test","speaker_test"):
            self.fields[field].required=False

    class Meta:
        model=Device
        fields="__all__"
        widgets={"inspection_video": forms.ClearableFileInput(attrs={"accept":"video/mp4,video/webm,.mp4,.webm"})}

    def clean_inspection_video(self):
        from pathlib import Path
        clip=self.cleaned_data.get("inspection_video")
        if not clip or not hasattr(clip, "content_type"):
            return clip
        if clip.size > 40 * 1024 * 1024:
            raise forms.ValidationError("Choose a video smaller than 40 MB.")
        head=clip.read(4096)
        clip.seek(0)
        ext=Path(clip.name).suffix.lower()
        if ext==".mp4" and head[4:8]==b"ftyp" and len(head)>=16:
            return clip
        if ext==".webm" and head.startswith(bytes.fromhex("1a45dfa3")) and b"webm" in head:
            return clip
        raise forms.ValidationError("Choose an MP4 or WebM video file.")

    def clean(self):
        data=super().clean()
        for field in ("display_test","camera_test","speaker_test"):
            data[field]=data.get(field) or "unchecked"
        if self.instance.pk and OrderLine.objects.filter(device_id=self.instance.pk).exists() and data.get("state")!="sold":raise forms.ValidationError("Purchased units must remain sold. Add another device under a new ID.")
        return data
@admin.register(Device)
class Devices(admin.ModelAdmin):
    form=DeviceForm;inlines=[Photos]
    fieldsets = (
        ("Device identity", {"fields": ("unit","brand","model","condition","colour","ram","storage")}),
        ("Pricing & stock", {"fields": ("price","original_price","state","published","featured","demo")}),
        ("Inspection video", {"fields": ("inspection_video",)}),
        ("Inspection report", {"fields": ("grade","wear","battery","repairs","age_months")}),
        ("Deal & finance", {"fields": ("certified","packaging","steal_deal","finance_options","payment_benefits")}),
        ("Functional checks", {"fields": ("display_test","camera_test","speaker_test","other_tests")}),
        ("Included with this unit", {"fields": ("accessories","warranty","bill")}),
    )
    list_display=("unit","model","condition","grade","battery","price","state","featured","published")
    list_filter=("condition","state","brand","published","featured");search_fields=("unit","model")
    actions=["inventory_csv"]
    def save_model(self, request, obj, form, change):
        obj._owner_added_stock = False
        super().save_model(request, obj, form, change)

    def response_add(self, request, obj, post_url_continue=None):
        if "_addanother" not in request.POST and "_continue" not in request.POST and "_popup" not in request.POST:
            from django.shortcuts import redirect
            from django.urls import reverse
            return redirect(reverse("owner_desk") + "?q=" + obj.pk)
        return super().response_add(request, obj, post_url_continue)

    def get_readonly_fields(self,request,obj=None):return ("unit","created") if obj else ("created",)
    @admin.action(description="Export selected inventory as CSV")
    def inventory_csv(self,request,qs):
        fields=["unit","brand","model","condition","ram","storage","colour","original_price","price","battery","grade","age_months","warranty","bill","accessories","repairs","wear","state","quantity","discount"]
        return export("inventory",[fields]+[[getattr(x,f) for f in fields] for x in qs])
class Lines(admin.TabularInline):
    model=OrderLine;extra=0;can_delete=False;readonly_fields=("device","title","total","kit","warranty")
    def has_add_permission(self,*args):return False
@admin.register(Order)
class Orders(admin.ModelAdmin):
    list_display=("id","user","total","status","created");readonly_fields=("id","user","total","fingerprint","created");inlines=[Lines]
    list_filter=("status","created")
    def has_add_permission(self,*args):return False
    def has_delete_permission(self,*args):return False
    def changelist_view(self,request,extra_context=None):
        return super().changelist_view(request,{"title":f"Sales · {Order.objects.count()} orders · ₹{Order.objects.aggregate(s=Sum('total'))['s'] or 0:,} demo revenue"})
@admin.register(Subscription)
class Subscribers(admin.ModelAdmin):
    list_display=("name","user","email","consent","brands","minimum","maximum")
    search_fields=("name","email");list_filter=("consent","email_alerts","whatsapp_alerts","push_alerts")
admin.site.unregister(User)
@admin.register(User)
class Customers(UserAdmin):
    actions=["customer_csv"]
    @admin.action(description="Export selected customers as CSV")
    def customer_csv(self,request,qs):
        return export("customers",[["Username","Name","Email","Active"]]+list(qs.values_list("username","first_name","email","is_active")))
@admin.register(StoreSettings)
class SettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self,request):return not StoreSettings.objects.exists() and super().has_add_permission(request)
admin.site.register(Review)


from .models import StoreLead, TradePhoto

class LeadPhotos(admin.TabularInline):
    model=TradePhoto
    extra=0
    fields=("view_photo",)
    readonly_fields=("view_photo",)
    def view_photo(self,obj):
        from django.utils.html import format_html
        from django.urls import reverse
        return format_html('<a href="{}">Open inspection photo</a>',reverse("lead_photo",args=[obj.pk]))
    def has_add_permission(self,request,obj=None):return False

@admin.register(StoreLead)
class StoreLeads(admin.ModelAdmin):
    list_display=("name","kind","device","stage","assigned_to","visit_date","follow_up","created")
    list_filter=("kind","stage","assigned_to")
    search_fields=("name","whatsapp","device__unit","device__model")
    readonly_fields=("payment_state","confirmation","payment_reference","payment_link","token_amount","agreed_price","hold_expires","valuation","created")
    inlines=[LeadPhotos]
