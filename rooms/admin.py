from django.contrib import admin

from .models import Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("id", "label", "beds", "view", "has_active_bookings")
    list_filter = ("view", "beds")
    search_fields = ("label",)
    ordering = ("id",)

    @admin.display(boolean=True, description="Has Active Bookings")
    def has_active_bookings(self, obj):
        return obj.has_active_bookings()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False