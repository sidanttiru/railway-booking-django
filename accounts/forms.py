from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegistrationForm(UserCreationForm):
    email = forms.EmailField()

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "password1", "password2")

    def clean_email(self):
        value = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise forms.ValidationError("An account already uses this email address.")
        return value

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CUSTOMER
        if commit:
            user.save()
        return user


class RepresentativeForm(forms.ModelForm):
    password = forms.CharField(
        label="New password", widget=forms.PasswordInput, required=False,
        help_text="Required for a new representative. Leave blank to keep the existing password.",
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "is_active")

    def clean_email(self):
        value = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An account already uses this email address.")
        return value

    def clean_password(self):
        value = self.cleaned_data.get("password", "")
        if not self.instance.pk and not value:
            raise forms.ValidationError("Enter a password for the new representative.")
        if value:
            candidate = User(
                username=self.cleaned_data.get("username", ""),
                email=self.cleaned_data.get("email", ""),
                first_name=self.cleaned_data.get("first_name", ""),
                last_name=self.cleaned_data.get("last_name", ""),
            )
            password_validation.validate_password(value, candidate)
        return value

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.REP
        # Role management never grants Django staff/superuser privileges.
        user.is_staff = False
        user.is_superuser = False
        if self.cleaned_data.get("password"):
            user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user
