from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone


class Room(models.Model):

    class View(models.TextChoices):
        SEA = "sea", "Sea"
        MOUNTAIN = "mountain", "Mountain"
        YARD = "yard", "Yard"

    label = models.CharField(max_length=100, unique=True)

    beds = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ]
    )

    view = models.CharField(
        max_length=8,
        choices=View.choices,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(beds__gte=1, beds__lte=5),
                name="room_valid_beds",
            ),
            models.CheckConstraint(
                condition=models.Q(view__in=["sea", "mountain", "yard"]),
                name="room_valid_view",
            ),
        ]

    def has_active_bookings(self):
        return self.bookings.filter(
            check_out__gt=timezone.now()
        ).exists()

    def __str__(self):
        return self.label