from django.db import transaction

from rooms.models import Room
from .models import Booking


def has_overlapping_booking(room, check_in, check_out):
    return Booking.objects.filter(
        room=room,
        check_in__lt=check_out,
        check_out__gt=check_in,
    ).exists()


@transaction.atomic
def create_booking(user, beds, view, check_in, check_out):
    rooms = Room.objects.select_for_update().filter(
        beds=beds,
        view=view,
    ).order_by("id")

    for room in rooms:
        if not has_overlapping_booking(
            room, check_in, check_out
        ):
            return Booking.objects.create(
                user=user,
                room=room,
                check_in=check_in,
                check_out=check_out,
            )

    return None