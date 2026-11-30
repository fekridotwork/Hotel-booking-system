from django.db import transaction

from .models import Room


class RoomUpdateConflictError(Exception):
    """Raised when room specifications cannot be changed."""
    pass


class RoomDeleteConflictError(Exception):
    """Raised when a room with bookings cannot be deleted."""
    pass


@transaction.atomic
def update_room(room_id, validated_data):
    room = Room.objects.select_for_update().get(pk=room_id)

    new_beds = validated_data.get("beds", room.beds)
    new_view = validated_data.get("view", room.view)

    beds_changed = new_beds != room.beds
    view_changed = new_view != room.view

    if (beds_changed or view_changed) and room.has_active_bookings():
        raise RoomUpdateConflictError(
            "Cannot change room capacity or view while "
            "it has current or future bookings."
        )

    room.label = validated_data.get("label", room.label)
    room.beds = new_beds
    room.view = new_view

    room.save()

    return room

@transaction.atomic
def delete_room(room_id):
    room = Room.objects.select_for_update().get(pk=room_id)

    if room.bookings.exists():
        raise RoomDeleteConflictError(
            "Cannot delete a room with existing bookings."
        )

    room.delete()