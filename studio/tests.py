import io
import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.test import override_settings
from django.urls import reverse

from .models import QRCode
from .qr_utils import build_payload, render_qr


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AccountTests(TestCase):
    def test_registration_creates_active_account_without_email_verification(self):
        password = "Violet-Train-68-Copper"
        response = self.client.post(
            reverse("register"),
            {
                "username": "qrmember",
                "email": "member@example.com",
                "password1": password,
                "password2": password,
            },
        )
        self.assertRedirects(response, reverse("dashboard"))
        user = User.objects.get(username="qrmember")
        self.assertTrue(user.is_active)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

        self.client.post(reverse("logout"))
        response = self.client.post(
            reverse("login"), {"username": "member@example.com", "password": password}
        )
        self.assertRedirects(response, reverse("dashboard"))

    def test_changing_email_requires_verification_again(self):
        user = User.objects.create_user(
            username="profileuser",
            email="old@example.com",
            password="Violet-Train-68-Copper",
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("profile"),
            {
                "first_name": "Ada",
                "last_name": "Lovelace",
                "email": "new@example.com",
            },
        )
        self.assertTemplateUsed(response, "registration/check_email.html")
        user.refresh_from_db()
        self.assertEqual(user.email, "new@example.com")
        self.assertFalse(user.is_active)
        token = re.search(r"/verificar/([^/]+)", mail.outbox[0].body).group(1)
        self.client.get(reverse("verify_email", args=[token]))
        user.refresh_from_db()
        self.assertTrue(user.is_active)


class QRPayloadTests(TestCase):
    def test_builds_payloads_for_common_content_types(self):
        self.assertEqual(build_payload("website", "example.com"), "https://example.com")
        self.assertEqual(build_payload("whatsapp", "+54 261 555 1234"), "https://wa.me/542615551234")
        self.assertEqual(build_payload("location", "-32.89,-68.84"), "geo:-32.89,-68.84")

    def test_rejects_non_http_redirect_schemes(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            build_payload("website", "javascript:alert(1)")

    def test_renders_png_and_svg(self):
        from PIL import Image

        user = User.objects.create_user(username="qr-user", password="long-test-password")
        qr_code = QRCode.objects.create(
            owner=user,
            name="Mi web",
            content_type=QRCode.ContentType.WEBSITE,
            content="https://example.com",
        )
        png, png_type = render_qr(qr_code, "https://example.com", "png")
        svg, svg_type = render_qr(qr_code, "https://example.com", "svg")
        self.assertTrue(png.startswith(b"\x89PNG"))
        with Image.open(io.BytesIO(png)) as image:
            self.assertEqual(image.size, (qr_code.size, qr_code.size))
        self.assertIn(b"<svg", svg[:500])
        self.assertEqual((png_type, svg_type), ("image/png", "image/svg+xml"))

    def test_long_payload_keeps_modules_large_enough_to_scan(self):
        from PIL import Image

        user = User.objects.create_user(username="long-qr-user", password="long-test-password")
        qr_code = QRCode.objects.create(
            owner=user,
            name="QR largo",
            content_type=QRCode.ContentType.TEXT,
            content="x" * 1200,
            size=256,
        )
        png, _ = render_qr(qr_code, qr_code.content)

        with Image.open(io.BytesIO(png)) as image:
            self.assertGreater(image.width, qr_code.size)
            self.assertEqual(image.width, image.height)

    def test_transparent_background_is_preserved_in_png_and_svg(self):
        import io

        from PIL import Image

        user = User.objects.create_user(username="transparent-user", password="long-test-password")
        qr_code = QRCode.objects.create(
            owner=user,
            name="QR transparente",
            content_type=QRCode.ContentType.TEXT,
            content="transparente",
            transparent_background=True,
        )
        png, _ = render_qr(qr_code, qr_code.content, "png")
        svg, _ = render_qr(qr_code, qr_code.content, "svg")
        with Image.open(io.BytesIO(png)) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.getpixel((0, 0))[3], 0)
        self.assertNotIn(b"#FFFFFF", svg)

    def test_static_qr_content_cannot_be_changed(self):
        from django.core.exceptions import ValidationError

        user = User.objects.create_user(username="static-user", password="long-test-password")
        qr_code = QRCode.objects.create(
            owner=user,
            name="QR fijo",
            content_type=QRCode.ContentType.TEXT,
            content="contenido original",
        )
        qr_code.content = "contenido distinto"
        with self.assertRaises(ValidationError):
            qr_code.save()


class QRAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="long-test-password")
        self.other = User.objects.create_user(username="other", password="long-test-password")
        self.qr_code = QRCode.objects.create(
            owner=self.owner,
            name="Tienda",
            kind=QRCode.Kind.DYNAMIC,
            content_type=QRCode.ContentType.WEBSITE,
            content="https://example.com/store",
        )

    def test_private_qr_is_not_visible_to_other_users(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("qr_detail", args=[self.qr_code.pk]))
        self.assertEqual(response.status_code, 404)

    def test_dynamic_qr_records_scan_and_redirects(self):
        response = self.client.get(reverse("public_qr", args=[self.qr_code.slug]))
        self.qr_code.refresh_from_db()
        self.assertRedirects(response, "https://example.com/store", fetch_redirect_response=False)
        self.assertEqual(self.qr_code.scan_count, 1)
        self.assertEqual(self.qr_code.scans.count(), 1)

    def test_preview_is_an_actual_png_and_is_owner_scoped(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("preview_qr", args=[self.qr_code.pk]))
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("preview_qr", args=[self.qr_code.pk])).status_code, 404)

    def test_unsaved_preview_renders_uploaded_logo_without_persisting_qr(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        self.client.force_login(self.owner)
        logo_buffer = io.BytesIO()
        Image.new("RGB", (16, 16), (34, 107, 75)).save(logo_buffer, format="PNG")
        saved_count = QRCode.objects.count()
        response = self.client.post(
            reverse("preview_new_qr"),
            {
                "name": "QR de prueba",
                "kind": QRCode.Kind.STATIC,
                "content_type": QRCode.ContentType.WEBSITE,
                "content": "example.com",
                "dark_color": "#17211D",
                "light_color": "#FFFFFF",
                "module_style": QRCode.ModuleStyle.SQUARE,
                "finder_style": QRCode.FinderStyle.SQUARE,
                "error_correction": QRCode.ErrorCorrection.Q,
                "size": "512",
                "logo": SimpleUploadedFile(
                    "logo.png", logo_buffer.getvalue(), content_type="image/png"
                ),
            },
        )

        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))
        self.assertEqual(QRCode.objects.count(), saved_count)

    def test_static_edit_preview_uses_locked_content_without_persisting(self):
        qr_code = QRCode.objects.create(
            owner=self.owner,
            name="QR fijo",
            content_type=QRCode.ContentType.TEXT,
            content="contenido fijo",
        )
        self.client.force_login(self.owner)
        saved_count = QRCode.objects.count()
        response = self.client.post(
            reverse("preview_existing_qr", args=[qr_code.pk]),
            {
                "name": qr_code.name,
                "dark_color": qr_code.dark_color,
                "light_color": qr_code.light_color,
                "module_style": qr_code.module_style,
                "finder_style": qr_code.finder_style,
                "error_correction": qr_code.error_correction,
                "size": str(qr_code.size),
            },
        )

        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))
        self.assertEqual(QRCode.objects.count(), saved_count)

        self.client.force_login(self.other)
        self.assertEqual(
            self.client.post(reverse("preview_existing_qr", args=[qr_code.pk])).status_code,
            404,
        )
