from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone


MIN_ROOM_BEDS = 1
MAX_ROOM_BEDS = 5


class RoomView(models.TextChoices):
    SEA = "sea", "Sea"
    MOUNTAIN = "mountain", "Mountain"
    YARD = "yard", "Yard"


class Room(models.Model):
    label = models.CharField(max_length=100, unique=True)

    beds = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(MIN_ROOM_BEDS),
            MaxValueValidator(MAX_ROOM_BEDS),
        ]
    )

    view = models.CharField(
        max_length=8,
        choices=RoomView.choices,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    beds__gte=MIN_ROOM_BEDS,
                    beds__lte=MAX_ROOM_BEDS,
                ),
                name="room_valid_beds",
            ),
            models.CheckConstraint(
                condition=models.Q(view__in=RoomView.values),
                name="room_valid_view",
            ),
        ]

    def has_active_bookings(self):
        return self.bookings.filter(
            check_out__gt=timezone.now()
        ).exists()

    def __str__(self):
        return self.label