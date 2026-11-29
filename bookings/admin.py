from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "room",
        "check_in",
        "check_out",
    )

    list_filter = ("check_in", "check_out")

    search_fields = (
        "user__username",
        "room__label",
    )

    list_select_related = ("user", "room")

    ordering = ("-check_in",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False