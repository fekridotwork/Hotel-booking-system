from django.contrib import admin

from .models import Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("id", "label", "beds", "view")
    list_filter = ("beds", "view")
    search_fields = ("label",)
    ordering = ("id",)

    def get_readonly_fields(self, request, obj=None):
        if obj is not None and obj.has_active_bookings():
            return ("beds", "view")

        return ()