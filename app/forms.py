from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from .models import Event


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = ("username", "email", "first_name", "last_name")
        widgets = {
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
        }


class ProfileForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ("email", "first_name", "last_name")
        widgets = {
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
        }


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = [
            "title", "slug", "category", "description", "venue", "city",
            "event_date", "start_time", "end_time", "ticket_price",
            "capacity", "image_url", "is_published",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "event_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
            "ticket_price": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "capacity": forms.NumberInput(attrs={"min": "1"}),
        }

    def clean_event_date(self):
        value = self.cleaned_data["event_date"]
        if value < timezone.localdate():
            raise forms.ValidationError("Event date cannot be in the past.")
        return value

    def clean_ticket_price(self):
        value = self.cleaned_data["ticket_price"]
        if value < 0:
            raise forms.ValidationError("Ticket price cannot be negative.")
        return value

    def clean_capacity(self):
        value = self.cleaned_data["capacity"]
        if value < 1:
            raise forms.ValidationError("Capacity must be at least 1.")
        return value
