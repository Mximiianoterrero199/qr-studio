from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import EmailOrUsernameAuthenticationForm

urlpatterns = [
    path("", views.home, name="home"),
    path("registro/", views.register, name="register"),
    path("verificar/<str:token>/", views.verify_email, name="verify_email"),
    path("ingresar/", views.StudioLoginView.as_view(authentication_form=EmailOrUsernameAuthenticationForm), name="login"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("recuperar/", auth_views.PasswordResetView.as_view(template_name="registration/password_reset_form.html"), name="password_reset"),
    path("recuperar/enviado/", auth_views.PasswordResetDoneView.as_view(template_name="registration/password_reset_done.html"), name="password_reset_done"),
    path("recuperar/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(template_name="registration/password_reset_confirm.html"), name="password_reset_confirm"),
    path("recuperar/completo/", auth_views.PasswordResetCompleteView.as_view(template_name="registration/password_reset_complete.html"), name="password_reset_complete"),
    path("clave/cambiar/", auth_views.PasswordChangeView.as_view(template_name="registration/password_change_form.html"), name="password_change"),
    path("clave/cambiada/", auth_views.PasswordChangeDoneView.as_view(template_name="registration/password_change_done.html"), name="password_change_done"),
    path("panel/", views.dashboard, name="dashboard"),
    path("qr/nuevo/", views.create_qr, name="create_qr"),
    path("qr/vista-previa/", views.live_preview, name="live_preview"),
    path("qr/<int:pk>/", views.qr_detail, name="qr_detail"),
    path("qr/<int:pk>/editar/", views.edit_qr, name="edit_qr"),
    path("qr/<int:pk>/eliminar/", views.delete_qr, name="delete_qr"),
    path("qr/previsualizar/", views.preview_new_qr, name="preview_new_qr"),
    path("qr/<int:pk>/previsualizar/", views.preview_existing_qr, name="preview_existing_qr"),
    path("qr/<int:pk>/vista-previa/", views.preview_qr, name="preview_qr"),
    path("qr/<int:pk>/descargar/<str:output_format>/", views.download_qr, name="download_qr"),
    path("r/<slug:slug>/", views.public_qr, name="public_qr"),
    path("perfil/", views.profile, name="profile"),
    path("perfil/eliminar/", views.delete_account, name="delete_account"),
]