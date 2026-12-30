import io
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlsplit

import qrcode
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from PIL import Image, ImageDraw
from qrcode.image.svg import SvgPathImage

from .models import QRCode


ERROR_LEVELS = {
    QRCode.ErrorCorrection.L: qrcode.constants.ERROR_CORRECT_L,
    QRCode.ErrorCorrection.M: qrcode.constants.ERROR_CORRECT_M,
    QRCode.ErrorCorrection.Q: qrcode.constants.ERROR_CORRECT_Q,
    QRCode.ErrorCorrection.H: qrcode.constants.ERROR_CORRECT_H,
}


def _http_url(value):
    value = value.strip()
    if not value:
        raise ValidationError("Ingresá una dirección web.")
    parsed = urlsplit(value)
    if parsed.scheme and parsed.scheme.lower() not in {"http", "https"}:
        raise ValidationError("Usá una dirección web válida con HTTP o HTTPS.")
    if not parsed.scheme:
        value = f"https://{value}"
        parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValidationError("Usá una dirección web válida con HTTP o HTTPS.")
    return value


def build_payload(content_type, content):
    value = content.strip()
    if not value:
        raise ValidationError("El contenido no puede quedar vacío.")

    if content_type in {"website", "catalog", "menu", "file"}:
        return _http_url(value)
    if content_type == "whatsapp":
        phone = re.sub(r"\D", "", value)
        if len(phone) < 8:
            raise ValidationError("Ingresá un número con código de país.")
        return f"https://wa.me/{phone}"
    if content_type == "instagram":
        handle = value.removeprefix("@").strip("/")
        return _http_url(value) if "://" in value else f"https://instagram.com/{quote(handle)}"
    if content_type == "facebook":
        return _http_url(value) if "://" in value else f"https://facebook.com/{quote(value.strip('/'))}"
    if content_type == "tiktok":
        handle = value.removeprefix("@").strip("/")
        return _http_url(value) if "://" in value else f"https://tiktok.com/@{quote(handle)}"
    if content_type == "email":
        address = value.removeprefix("mailto:")
        validate_email(address)
        return f"mailto:{address}"
    if content_type == "phone":
        return f"tel:{value}"
    if content_type == "location":
        parts = [part.strip() for part in value.split(",")]
        if len(parts) != 2:
            raise ValidationError("Ingresá latitud y longitud separadas por coma.")
        try:
            latitude, longitude = map(float, parts)
        except ValueError as exc:
            raise ValidationError("La ubicación debe contener coordenadas válidas.") from exc
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValidationError("Las coordenadas están fuera de rango.")
        return f"geo:{latitude},{longitude}"
    if content_type == "wifi" and not value.startswith("WIFI:"):
        raise ValidationError("Usá el formato WIFI:T:WPA;S:nombre;P:contraseña;;")
    return value


def render_qr(qr_code, payload, output_format="png", logo_file=None):
    correction = ERROR_LEVELS.get(qr_code.error_correction, qrcode.constants.ERROR_CORRECT_M)
    qr = qrcode.QRCode(
        version=None,
        error_correction=correction,
        box_size=10,
        border=4,
    )
    qr.add_data(payload)
    qr.make(fit=True)

    if output_format == "svg":
        image = qr.make_image(
            image_factory=SvgPathImage,
            fill_color=qr_code.dark_color,
        )
        output = io.BytesIO()
        image.save(output)
        svg = ET.fromstring(output.getvalue())
        if not qr_code.transparent_background:
            background = ET.Element(
                "{http://www.w3.org/2000/svg}rect",
                {
                    "fill": qr_code.light_color,
                    "x": "0",
                    "y": "0",
                    "width": "100%",
                    "height": "100%",
                },
            )
            svg.insert(0, background)
        return ET.tostring(svg, encoding="utf-8", xml_declaration=True), "image/svg+xml"

    matrix = qr.get_matrix()
    box = max(3, qr_code.size // len(matrix))
    matrix_size = len(matrix) * box
    canvas_size = max(qr_code.size, matrix_size)
    matrix_offset = (canvas_size - matrix_size) // 2
    if qr_code.transparent_background:
        image = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    else:
        image = Image.new("RGB", (canvas_size, canvas_size), qr_code.light_color)
    draw = ImageDraw.Draw(image)
    finder_regions = (
        (qr.border, qr.border),
        (qr.border, len(matrix) - qr.border - 7),
        (len(matrix) - qr.border - 7, qr.border),
    )
    for row_index, row in enumerate(matrix):
        for column_index, is_dark in enumerate(row):
            if not is_dark:
                continue
            left = matrix_offset + column_index * box
            top = matrix_offset + row_index * box
            right = left + box - 1
            bottom = top + box - 1
            bounds = (left, top, right, bottom)
            in_finder = any(
                finder_top <= row_index < finder_top + 7
                and finder_left <= column_index < finder_left + 7
                for finder_top, finder_left in finder_regions
            )
            style = qr_code.finder_style if in_finder else qr_code.module_style
            if style == QRCode.FinderStyle.CIRCLE or style == QRCode.ModuleStyle.DOTS:
                draw.ellipse(bounds, fill=qr_code.dark_color)
            elif style == QRCode.FinderStyle.ROUNDED or style == QRCode.ModuleStyle.ROUNDED:
                draw.rounded_rectangle(bounds, radius=box // 3, fill=qr_code.dark_color)
            else:
                draw.rectangle(bounds, fill=qr_code.dark_color)

    if qr_code.logo or logo_file:
        try:
            if logo_file:
                logo_file.seek(0)
                logo_source = logo_file
            else:
                logo_source = qr_code.logo.path
            with Image.open(logo_source) as source:
                logo = source.convert("RGBA")
                logo.thumbnail((canvas_size // 5, canvas_size // 5))
            padding = max(6, box)
            backing = Image.new(
                "RGBA", (logo.width + padding * 2, logo.height + padding * 2), "white"
            )
            backing.alpha_composite(logo, (padding, padding))
            image = image.convert("RGBA")
            image.alpha_composite(
                backing,
                ((canvas_size - backing.width) // 2, (canvas_size - backing.height) // 2),
            )
        except (OSError, ValueError):
            pass

    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue(), "image/png"