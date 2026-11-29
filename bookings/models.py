from django.conf import settings
from django.db import models

from rooms.models import Room


class Booking(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    room = models.ForeignKey(
        Room,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    check_in = models.DateTimeField()
    check_out = models.DateTimeField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    check_out__gt=models.F("check_in")
                ),
                name="booking_valid_dates",
            ),
        ]

        indexes = [
            models.Index(
                fields=["room", "check_in", "check_out"],
                name="booking_room_dates_idx",
            ),
        ]

    def __str__(self):
        return f"Booking {self.pk} - {self.room.label}"