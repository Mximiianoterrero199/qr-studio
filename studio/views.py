import re

from django import forms
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ProfileForm, QRCodeForm, RegistrationForm
from .models import QRCode, QRScan
from .qr_utils import build_payload, render_qr


def send_verification_email(request, user):
    from django.core.mail import send_mail

    token = signing.dumps({"user_id": user.pk}, salt="studio-email-verification")
    verify_url = request.build_absolute_uri(reverse("verify_email", args=[token]))
    send_mail(
        "Verificá tu correo en QR Studio",
        f"Para activar tu cuenta, abrí este enlace: {verify_url}",
        None,
        [user.email],
    )


class StudioLoginView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True


def home(request):
    return redirect("dashboard" if request.user.is_authenticated else "login")


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.email = form.cleaned_data["email"]
        user.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Tu cuenta ya está lista.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


def verify_email(request, token):
    try:
        data = signing.loads(token, salt="studio-email-verification", max_age=60 * 60 * 24)
        user = User.objects.get(pk=data["user_id"], is_active=False)
    except (signing.BadSignature, signing.SignatureExpired, User.DoesNotExist, KeyError):
        return render(request, "registration/verification_invalid.html", status=400)
    user.is_active = True
    user.save(update_fields=["is_active"])
    login(request, user)
    messages.success(request, "Correo verificado. Tu cuenta ya está activa.")
    return redirect("dashboard")


@login_required
def dashboard(request):
    codes = QRCode.objects.filter(owner=request.user)
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("kind", "")
    if query:
        codes = codes.filter(Q(name__icontains=query) | Q(content__icontains=query))
    if kind in QRCode.Kind.values:
        codes = codes.filter(kind=kind)
    context = {
        "codes": codes[:100],
        "total_codes": QRCode.objects.filter(owner=request.user).count(),
        "dynamic_codes": QRCode.objects.filter(owner=request.user, kind=QRCode.Kind.DYNAMIC).count(),
        "total_scans": QRCode.objects.filter(owner=request.user).aggregate(total=models_sum("scan_count"))["total"] or 0,
        "query": query,
        "selected_kind": kind,
    }
    return render(request, "studio/dashboard.html", context)


def models_sum(field):
    from django.db.models import Sum

    return Sum(field)


@login_required
def create_qr(request):
    form = QRCodeForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        qr_code = form.save(commit=False)
        qr_code.owner = request.user
        qr_code.save()
        messages.success(request, "El código QR se guardó correctamente.")
        return redirect("qr_detail", pk=qr_code.pk)
    return render(request, "studio/qr_form.html", {"form": form, "title": "Crear código QR"})


@login_required
def qr_detail(request, pk):
    qr_code = get_object_or_404(QRCode, pk=pk, owner=request.user)
    scans = qr_code.scans.all()[:10]
    return render(
        request,
        "studio/qr_detail.html",
        {"qr_code": qr_code, "preview_url": qr_code.public_url(request), "scans": scans},
    )


@login_required
def edit_qr(request, pk):
    qr_code = get_object_or_404(QRCode, pk=pk, owner=request.user)
    form = QRCodeForm(request.POST or None, request.FILES or None, instance=qr_code)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Los cambios se guardaron.")
        return redirect("qr_detail", pk=qr_code.pk)
    return render(
        request,
        "studio/qr_form.html",
        {"form": form, "title": "Editar código QR", "qr_code": qr_code},
    )


@login_required
@require_POST
def delete_qr(request, pk):
    qr_code = get_object_or_404(QRCode, pk=pk, owner=request.user)
    qr_code.delete()
    messages.success(request, "El código QR se eliminó.")
    return redirect("dashboard")


@login_required
def download_qr(request, pk, output_format):
    qr_code = get_object_or_404(QRCode, pk=pk, owner=request.user)
    if output_format not in {"png", "svg"}:
        raise Http404
    payload = qr_code.public_url(request) if qr_code.kind == QRCode.Kind.DYNAMIC else build_payload(
        qr_code.content_type, qr_code.content
    )
    data, content_type = render_qr(qr_code, payload, output_format)
    response = HttpResponse(data, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="qr-{qr_code.pk}.{output_format}"'
    return response


@login_required
@require_POST
def live_preview(request):
    """Genera la vista previa con los datos del formulario, sin guardar nada."""
    pk = request.POST.get("pk", "")
    saved = get_object_or_404(QRCode, pk=pk, owner=request.user) if pk.isdigit() else None
    qr_code = saved or QRCode()

    fields = ("kind", "content_type", "content", "dark_color", "light_color",
              "module_style", "finder_style", "error_correction")
    for name in fields:
        if name in request.POST:
            setattr(qr_code, name, request.POST[name])
    qr_code.transparent_background = "transparent_background" in request.POST
    qr_code.size = 512
    if request.POST.get("logo-clear"):
        qr_code.logo = None

    hex_color = re.compile(r"#[0-9A-Fa-f]{6}")
    if not all(hex_color.fullmatch(c) for c in (qr_code.dark_color, qr_code.light_color)):
        return HttpResponse("Color no válido.", status=400)

    try:
        logo = request.FILES.get("logo")
        if logo:
            if logo.size > 5 * 1024 * 1024:
                raise ValidationError("El logotipo no puede superar 5 MB.")
            logo = forms.ImageField().clean(logo)
            if max(logo.image.size) > 4096:
                raise ValidationError("El logotipo no puede superar 4096 × 4096 px.")
            logo.seek(0)
        payload = build_payload(qr_code.content_type, qr_code.content)
        if qr_code.kind == QRCode.Kind.DYNAMIC:
            payload = (saved.public_url(request) if saved and saved.slug
                       else request.build_absolute_uri("/r/vista-previa/"))
        data, content_type = render_qr(qr_code, payload, "png", logo_file=logo)
    except ValidationError as exc:
        return HttpResponse(" ".join(exc.messages), status=400)
    except ValueError:
        return HttpResponse("El contenido es demasiado largo para un QR.", status=400)

    response = HttpResponse(data, content_type=content_type)
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
def preview_qr(request, pk):
    qr_code = get_object_or_404(QRCode, pk=pk, owner=request.user)
    payload = qr_code.public_url(request) if qr_code.kind == QRCode.Kind.DYNAMIC else build_payload(
        qr_code.content_type, qr_code.content
    )
    data, content_type = render_qr(qr_code, payload, "png")
    response = HttpResponse(data, content_type=content_type)
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def _render_qr_form_preview(request, form):
    if not form.is_valid():
        return HttpResponse(status=400)

    qr_code = form.save(commit=False)
    payload = build_payload(qr_code.content_type, qr_code.content)
    if qr_code.kind == QRCode.Kind.DYNAMIC:
        qr_code.slug = qr_code.slug or "previewqr00000"
        payload = qr_code.public_url(request)

    data, content_type = render_qr(
        qr_code,
        payload,
        logo_file=request.FILES.get("logo"),
    )
    response = HttpResponse(data, content_type=content_type)
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def preview_new_qr(request):
    form = QRCodeForm(request.POST, request.FILES)
    return _render_qr_form_preview(request, form)


@login_required
@require_POST
def preview_existing_qr(request, pk):
    qr_code = get_object_or_404(QRCode, pk=pk, owner=request.user)
    form = QRCodeForm(request.POST, request.FILES, instance=qr_code)
    return _render_qr_form_preview(request, form)


def public_qr(request, slug):
    qr_code = get_object_or_404(QRCode, slug=slug, kind=QRCode.Kind.DYNAMIC)
    QRScan.objects.create(qr_code=qr_code)
    QRCode.objects.filter(pk=qr_code.pk).update(scan_count=F("scan_count") + 1)
    payload = build_payload(qr_code.content_type, qr_code.content)
    if payload.startswith(("https://", "http://")):
        return redirect(payload)
    return render(request, "studio/public_qr.html", {"qr_code": qr_code, "payload": payload})


@login_required
def profile(request):
    current_email = request.user.email.lower()
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        email_changed = form.cleaned_data["email"] != current_email
        user = form.save(commit=False)
        if email_changed:
            user.is_active = False
        user.save()
        if email_changed:
            send_verification_email(request, user)
            logout(request)
            return render(request, "registration/check_email.html", {"email_changed": True})
        messages.success(request, "Tu perfil se actualizó.")
        return redirect("profile")
    return render(request, "studio/profile.html", {"form": form})


@login_required
@require_POST
def delete_account(request):
    request.user.delete()
    messages.success(request, "La cuenta y sus códigos QR se eliminaron.")
    return redirect("login")