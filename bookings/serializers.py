from django.utils import timezone
from rest_framework import serializers

from rooms.models import RoomView, MIN_ROOM_BEDS, MAX_ROOM_BEDS
from .models import Booking
from .services import create_booking, NoAvailableRoomError


class BookingSerializer(serializers.ModelSerializer):
    beds = serializers.IntegerField(
        min_value=MIN_ROOM_BEDS,
        max_value=MAX_ROOM_BEDS,
        write_only=True,
    )

    view = serializers.ChoiceField(
        choices=RoomView.choices,
        write_only=True,
    )

    class Meta:
        model = Booking
        fields = (
            "id", "user", "beds", "view",
            "check_in", "check_out", "room",
        )
        read_only_fields = ("id", "room")

    def validate(self, attrs):
        check_in = attrs["check_in"]
        check_out = attrs["check_out"]

        if check_in < timezone.now():
            raise serializers.ValidationError({
                "check_in": "Check-in cannot be in the past."
            })

        if check_out <= check_in:
            raise serializers.ValidationError({
                "check_out": "Check-out must be after check-in."
            })

        return attrs

    def create(self, validated_data):
        try:
            return create_booking(**validated_data)

        except NoAvailableRoomError:
            raise serializers.ValidationError({
                "detail": "No matching room is available."
            })