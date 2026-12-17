from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Brand, Product, Profile

User = get_user_model()


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=Profile.Role.choices)
    organization = forms.CharField(max_length=160, required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["first_name", "last_name", "username", "email", "role", "organization"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Profile.objects.create(
                user=user,
                role=self.cleaned_data["role"],
                organization=self.cleaned_data.get("organization", ""),
            )
        return user


class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ["name", "code"]
        widgets = {"code": forms.TextInput(attrs={"placeholder": "Short unique code, e.g. NKE"})}

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["brand", "name", "category", "batch_number", "serial_number", "manufactured_at", "expires_at"]
        widgets = {
            "manufactured_at": forms.DateInput(attrs={"type": "date"}),
            "expires_at": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, manufacturer=None, **kwargs):
        super().__init__(*args, **kwargs)
        if manufacturer is not None:
            self.fields["brand"].queryset = Brand.objects.filter(manufacturer=manufacturer)

    def clean(self):
        cleaned = super().clean()
        manufactured = cleaned.get("manufactured_at")
        expires = cleaned.get("expires_at")
        if manufactured and expires and expires <= manufactured:
            self.add_error("expires_at", "Expiry date must be after the manufacture date.")
        return cleaned


class TransferForm(forms.Form):
    new_owner = forms.ModelChoiceField(queryset=User.objects.none(), label="Transfer to")

    def __init__(self, *args, current_owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_owner"].queryset = User.objects.exclude(pk=getattr(current_owner, "pk", None)).order_by("username")
