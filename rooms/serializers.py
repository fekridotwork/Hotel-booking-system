from django.db import IntegrityError, transaction
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound

from .models import Room
from .services import update_room, RoomUpdateConflictError


class RoomUpdateConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Room specifications cannot be changed."
    default_code = "room_update_conflict"


class RoomSerializer(serializers.ModelSerializer):

    class Meta:
        model = Room
        fields = ("id", "label", "beds", "view")
        read_only_fields = ("id",)

    @staticmethod
    def handle_integrity_error(exc):
        cause = exc.__cause__
        diag = getattr(cause, "diag", None)

        if (
            getattr(cause, "sqlstate", None) == "23505"
            and getattr(diag, "constraint_name", None)
            == "rooms_room_label_key"
        ):
            raise serializers.ValidationError({
                "label": ["Room with this label already exists."]
            }) from exc

        raise exc

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)

        except IntegrityError as exc:
            self.handle_integrity_error(exc)

    def update(self, instance, validated_data):
        try:
            return update_room(
                room_id=instance.pk,
                validated_data=validated_data,
            )

        except RoomUpdateConflictError as exc:
            raise RoomUpdateConflict(str(exc)) from exc

        except Room.DoesNotExist as exc:
            raise NotFound("Room no longer exists.") from exc

        except IntegrityError as exc:
            self.handle_integrity_error(exc)