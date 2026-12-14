from __future__ import annotations

from django import forms
from django.contrib.auth import password_validation

from .models import Akun


class IdentitasForm(forms.Form):
    identitas = forms.CharField(
        label="NPM / NIP",
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True, "inputmode": "numeric"}),
    )


class MasukForm(forms.Form):
    identitas = forms.CharField(
        label="NPM / NIP atau email kampus",
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        label="Password", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )


class VerifikasiForm(forms.Form):
    kode = forms.CharField(
        label="Kode OTP (6 digit)",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(
            attrs={"autocomplete": "one-time-code", "inputmode": "numeric", "pattern": "[0-9]{6}", "autofocus": True}
        ),
    )
    password1 = forms.CharField(
        label="Password baru", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    password2 = forms.CharField(
        label="Ulangi password baru", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    def __init__(self, *args, akun: Akun, **kwargs):
        super().__init__(*args, **kwargs)
        self.akun = akun
        self.fields["password1"].help_text = password_validation.password_validators_help_text_html()

    def clean_kode(self) -> str:
        kode = self.cleaned_data["kode"].strip()
        if not kode.isdigit():
            raise forms.ValidationError("Kode OTP hanya berisi angka.")
        return kode

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kedua password tidak sama.")
        if p1:
            if p1 == self.akun.username:
                self.add_error("password1", "Password tidak boleh sama dengan NPM/NIP.")
            try:
                password_validation.validate_password(p1, user=self.akun)
            except forms.ValidationError as err:
                self.add_error("password1", err)
        return data
