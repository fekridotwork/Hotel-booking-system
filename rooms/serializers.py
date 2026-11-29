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