from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from PIL import Image

from .models import QRCode
from .qr_utils import build_payload


class EmailOrUsernameAuthenticationForm(AuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username")
        if username:
            user = User.objects.filter(email__iexact=username).first()
            if user:
                self.cleaned_data["username"] = user.get_username()
        return super().clean()


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(label="Correo electrónico")

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]
        labels = {"username": "Nombre de usuario"}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Ya existe una cuenta con ese correo.")
        return email


class QRCodeForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.kind == QRCode.Kind.STATIC:
            for field_name in ("kind", "content_type", "content"):
                self.fields[field_name].disabled = True

    class Meta:
        model = QRCode
        fields = [
            "name", "kind", "content_type", "content", "dark_color", "light_color",
            "module_style", "finder_style", "error_correction", "size", "logo",
            "transparent_background",
        ]
        labels = {
            "name": "Nombre del QR",
            "kind": "Tipo de código",
            "content_type": "Tipo de contenido",
            "content": "Contenido o destino",
            "dark_color": "Color de módulos",
            "light_color": "Color de fondo",
            "module_style": "Estilo de puntos",
            "finder_style": "Estilo de esquinas",
            "error_correction": "Corrección de errores",
            "size": "Tamaño de descarga",
            "logo": "Logotipo (opcional)",
            "transparent_background": "Fondo transparente",
        }
        widgets = {
            "content": forms.Textarea(attrs={"rows": 4}),
            "dark_color": forms.TextInput(attrs={"type": "color"}),
            "light_color": forms.TextInput(attrs={"type": "color"}),
            "size": forms.Select(choices=[(256, "256 px"), (512, "512 px"), (768, "768 px"), (1024, "1024 px")]),
            "transparent_background": forms.CheckboxInput(),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("content") and cleaned.get("content_type"):
            try:
                build_payload(cleaned["content_type"], cleaned["content"])
            except ValidationError as exc:
                self.add_error("content", exc)
        if cleaned.get("logo"):
            logo = cleaned["logo"]
            if logo.size > 5 * 1024 * 1024:
                self.add_error("logo", "El logotipo no puede superar 5 MB.")
                return cleaned
            try:
                image = Image.open(logo)
                if image.format not in {"PNG", "JPEG", "WEBP"}:
                    self.add_error("logo", "Usá un logotipo PNG, JPEG o WEBP.")
                if image.width > 4096 or image.height > 4096:
                    self.add_error("logo", "El logotipo no puede superar 4096 × 4096 px.")
                image.verify()
            except (OSError, ValueError) as exc:
                self.add_error("logo", "El archivo debe ser una imagen válida.")
            if cleaned.get("error_correction") not in {
                QRCode.ErrorCorrection.Q,
                QRCode.ErrorCorrection.H,
            }:
                self.add_error(
                    "error_correction",
                    "Elegí corrección alta o máxima para usar un logotipo.",
                )
        return cleaned


class ProfileForm(forms.ModelForm):
    email = forms.EmailField(label="Correo electrónico")

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
        labels = {
            "first_name": "Nombre",
            "last_name": "Apellido",
            "email": "Correo electrónico",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ya existe una cuenta con ese correo.")
        return email