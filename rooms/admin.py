from django.contrib import admin
from django.core.exceptions import ValidationError

from .models import Room
from .services import update_room, delete_room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("id", "label", "beds", "view")
    list_filter = ("beds", "view")
    search_fields = ("label",)
    ordering = ("id",)

    def get_object(self, request, object_id, from_field=None):
        if request.method == "POST":
            queryset = self.get_queryset(request).select_for_update()

            model = queryset.model
            field = (
                model._meta.pk
                if from_field is None
                else model._meta.get_field(from_field)
            )

            try:
                return queryset.get(
                    **{field.name: field.to_python(object_id)}
                )

            except (
                model.DoesNotExist,
                ValueError,
                ValidationError,
            ):
                return None

        return super().get_object(
            request, object_id, from_field
        )

    def get_readonly_fields(self, request, obj=None):
        if obj is not None and obj.has_active_bookings():
            return ("beds", "view")

        return ()

    def save_model(self, request, obj, form, change):
        if not change:
            super().save_model(request, obj, form, change)
            return

        validated_data = {
            field: form.cleaned_data[field]
            for field in ("label", "beds", "view")
            if field in form.changed_data
            and field in form.cleaned_data
        }

        update_room(
            room_id=obj.pk,
            validated_data=validated_data,
        )

        obj.refresh_from_db()

    def delete_model(self, request, obj):
        delete_room(room_id=obj.pk)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)

        return actions