from .models import Booking


def has_overlapping_booking(room, check_in, check_out):
    return Booking.objects.filter(
        room=room,
        check_in__lt=check_out,
        check_out__gt=check_in,
    ).exists()