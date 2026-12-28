from django.contrib import admin

from .models import QRCode, QRScan


@admin.register(QRCode)
class QRCodeAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "kind", "content_type", "scan_count", "created_at")
    list_filter = ("kind", "content_type", "created_at")
    search_fields = ("name", "content", "owner__username", "owner__email")
    readonly_fields = ("slug", "scan_count", "created_at", "updated_at")


@admin.register(QRScan)
class QRScanAdmin(admin.ModelAdmin):
    list_display = ("qr_code", "scanned_at")
    list_filter = ("scanned_at",)