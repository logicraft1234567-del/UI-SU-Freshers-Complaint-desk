from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError

from .models import Category, Complaint
from .services import validate_evidence


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        return [single(f, initial) for f in files]


class ComplaintForm(forms.Form):
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(), empty_label=None,
        error_messages={"required": "Choose the category that fits best.", "invalid_choice": "Choose a category from the list."},
    )
    subject = forms.CharField(
        min_length=5, max_length=120,
        error_messages={"required": "Give your complaint a short title.", "min_length": "The title needs at least 5 characters."},
    )
    description = forms.CharField(
        min_length=20, max_length=4000, widget=forms.Textarea,
        error_messages={"required": "Describe what happened.", "min_length": "Add a little more detail (at least 20 characters) so an executive can act on it."},
    )
    location = forms.CharField(max_length=160, required=False)
    urgency = forms.ChoiceField(choices=Complaint.Urgency.choices, initial=Complaint.Urgency.ROUTINE)
    identity = forms.ChoiceField(choices=[("anonymous", "Anonymous"), ("identified", "Identified")], initial="anonymous")
    contact_name = forms.CharField(max_length=120, required=False)
    contact_email = forms.EmailField(required=False, error_messages={"invalid": "Enter a valid email address."})
    contact_phone = forms.CharField(max_length=30, required=False)
    evidence = MultipleFileField(required=False)
    website = forms.CharField(required=False)  # honeypot — humans never see this field

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_active=True)

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise ValidationError("Spam detected.")
        return ""

    def clean_evidence(self):
        files = self.cleaned_data.get("evidence") or []
        if len(files) > settings.EVIDENCE_MAX_FILES:
            raise ValidationError(f"Attach at most {settings.EVIDENCE_MAX_FILES} files.")
        for f in files:
            validate_evidence(f)
        return files

    def clean(self):
        data = super().clean()
        if data.get("identity") == "identified":
            if not data.get("contact_name", "").strip():
                self.add_error("contact_name", "Enter your name, or switch to anonymous.")
            if not (data.get("contact_email") or data.get("contact_phone", "").strip()):
                self.add_error("contact_email", "Give an email or phone number so an executive can reach you.")
        return data


class FollowUpForm(forms.Form):
    body = forms.CharField(
        min_length=2, max_length=2000, widget=forms.Textarea,
        error_messages={"required": "Write your message first.", "min_length": "Write your message first."},
    )


class TrackForm(forms.Form):
    reference = forms.CharField(max_length=40, error_messages={"required": "Enter the reference code you were given."})
