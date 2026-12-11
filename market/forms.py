from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Subscription
class Signup(UserCreationForm):
    email=forms.EmailField()
    class Meta(UserCreationForm.Meta):
        model=User
        fields=("username","first_name","email")
class Profile(forms.ModelForm):
    email=forms.EmailField()
    class Meta:model=User;fields=("first_name","last_name","email")
class Preferences(forms.ModelForm):
    class Meta:
        model=Subscription
        fields=("name","email","whatsapp","brands","models_wanted","storage_wanted","grade_wanted","minimum","maximum","email_alerts","whatsapp_alerts","push_alerts","consent")
        labels={"whatsapp":"WhatsApp number (international format)","models_wanted":"Preferred models","brands":"Preferred brands","minimum":"Minimum budget (₹)","maximum":"Maximum budget (₹)","consent":"I agree to receive future stock alerts matching these preferences."}

