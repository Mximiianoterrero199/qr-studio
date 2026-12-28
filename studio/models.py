import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse


class QRCode(models.Model):
    class Kind(models.TextChoices):
        STATIC = "static", "Estático"
        DYNAMIC = "dynamic", "Dinámico"

    class ContentType(models.TextChoices):
        WEBSITE = "website", "Sitio web"
        WHATSAPP = "whatsapp", "WhatsApp"
        INSTAGRAM = "instagram", "Instagram"
        FACEBOOK = "facebook", "Facebook"
        TIKTOK = "tiktok", "TikTok"
        CATALOG = "catalog", "Catálogo digital"
        MENU = "menu", "Menú digital"
        FILE = "file", "Archivo o documento"
        LOCATION = "location", "Ubicación"
        EMAIL = "email", "Correo electrónico"
        PHONE = "phone", "Teléfono"
        WIFI = "wifi", "Red Wi-Fi"
        VCARD = "vcard", "Tarjeta de contacto"
        TEXT = "text", "Texto personalizado"

    class ModuleStyle(models.TextChoices):
        SQUARE = "square", "Cuadrado"
        ROUNDED = "rounded", "Redondeado"
        DOTS = "dots", "Puntos"

    class ErrorCorrection(models.TextChoices):
        L = "L", "Bajo (7%)"
        M = "M", "Medio (15%)"
        Q = "Q", "Alto (25%)"
        H = "H", "Máximo (30%)"

    class FinderStyle(models.TextChoices):
        SQUARE = "square", "Cuadradas"
        ROUNDED = "rounded", "Redondeadas"
        CIRCLE = "circle", "Circulares"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="qr_codes",
        db_index=True,
    )
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.STATIC)
    content_type = models.CharField(max_length=20, choices=ContentType.choices)
    content = models.TextField()
    slug = models.SlugField(max_length=24, unique=True, null=True, blank=True)
    dark_color = models.CharField(
        max_length=7,
        default="#17211D",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Usá un color hexadecimal válido.")],
    )
    light_color = models.CharField(
        max_length=7,
        default="#FFFFFF",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Usá un color hexadecimal válido.")],
    )
    module_style = models.CharField(
        max_length=10, choices=ModuleStyle.choices, default=ModuleStyle.SQUARE
    )
    finder_style = models.CharField(
        max_length=10, choices=FinderStyle.choices, default=FinderStyle.SQUARE
    )
    transparent_background = models.BooleanField(default=False)
    error_correction = models.CharField(
        max_length=1, choices=ErrorCorrection.choices, default=ErrorCorrection.M
    )
    size = models.PositiveSmallIntegerField(default=512)
    logo = models.ImageField(upload_to="qr-logos/%Y/%m/", blank=True)
    scan_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "-created_at"], name="qr_owner_created_idx"),
            models.Index(fields=["owner", "kind"], name="qr_owner_kind_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = QRCode.objects.filter(pk=self.pk).values(
                "kind", "content_type", "content"
            ).first()
            if previous:
                if previous["kind"] != self.kind:
                    raise ValidationError("No se puede cambiar el tipo de un QR ya creado.")
                if previous["kind"] == self.Kind.STATIC and (
                    previous["content_type"] != self.content_type
                    or previous["content"] != self.content
                ):
                    raise ValidationError("El contenido de un QR estático no se puede modificar.")
        if self.kind == self.Kind.DYNAMIC and not self.slug:
            self.slug = secrets.token_urlsafe(10).replace("-", "a").replace("_", "b")
        elif self.kind == self.Kind.STATIC:
            self.slug = None
        super().save(*args, **kwargs)

    def public_url(self, request):
        if not self.slug:
            return ""
        return request.build_absolute_uri(reverse("public_qr", args=[self.slug]))

    def __str__(self):
        return self.name


class QRScan(models.Model):
    qr_code = models.ForeignKey(QRCode, on_delete=models.CASCADE, related_name="scans")
    scanned_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-scanned_at"]
        indexes = [models.Index(fields=["qr_code", "-scanned_at"], name="scan_qr_date_idx")]