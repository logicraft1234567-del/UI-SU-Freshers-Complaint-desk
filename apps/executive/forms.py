from django import forms
from django.contrib.auth import get_user_model

from apps.complaints.models import Category
from apps.core.models import Announcement

from .models import ExecProfile

User = get_user_model()


class AnnouncementForm(forms.ModelForm):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        style_widgets(self)

    class Meta:
        model = Announcement
        fields = ["title", "summary", "body", "is_pinned", "is_published"]
        labels = {"is_pinned": "Pin to the top", "is_published": "Visible to students"}
        widgets = {"body": forms.Textarea(attrs={"rows": 8}), "summary": forms.TextInput(attrs={"placeholder": "One sentence shown in lists (optional)"})}


class ExecCreateForm(forms.Form):
    username = forms.CharField(max_length=60)
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60)
    email = forms.EmailField(required=False)
    role = forms.ChoiceField(choices=ExecProfile.Role.choices, initial=ExecProfile.Role.OFFICER)
    title = forms.CharField(max_length=80, required=False, label="Office held")
    portfolio = forms.ModelMultipleChoiceField(queryset=Category.objects.all(), required=False, widget=forms.CheckboxSelectMultiple)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        style_widgets(self)

    def clean_username(self):
        u = self.cleaned_data["username"].strip().lower()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("That username is already taken.")
        return u


def style_widgets(form):
    for f in form.fields.values():
        w = f.widget
        if isinstance(w, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
            continue
        cls = "select" if isinstance(w, forms.Select) else "textarea" if isinstance(w, forms.Textarea) else "input"
        w.attrs["class"] = cls
