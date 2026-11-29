from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException

from rooms.models import Room
from .models import Booking
from .services import create_booking, NoAvailableRoomError


class NoAvailableRoom(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "No matching room is available."
    default_code = "no_available_room"


class BookingSerializer(serializers.ModelSerializer):
    beds = serializers.IntegerField(
        min_value=1,
        max_value=5,
        write_only=True,
    )

    view = serializers.ChoiceField(
        choices=Room.View.choices,
        write_only=True,
    )

    class Meta:
        model = Booking
        fields = (
            "id",
            "user",
            "beds",
            "view",
            "check_in",
            "check_out",
            "room",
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
        except NoAvailableRoomError as exc:
            raise NoAvailableRoom(str(exc)) from exc