from rest_framework import viewsets
from rest_framework.exceptions import ValidationError, NotFound

from .models import Room
from .serializers import RoomSerializer
from .services import delete_room, RoomDeleteConflictError


class RoomViewSet(viewsets.ModelViewSet):
    queryset = Room.objects.all().order_by("id")
    serializer_class = RoomSerializer

    def perform_destroy(self, instance):
        try:
            delete_room(room_id=instance.pk)

        except RoomDeleteConflictError:
            raise ValidationError(
                {"detail": "Cannot delete a room with existing bookings."}
            )

        except Room.DoesNotExist:
            raise NotFound("Room no longer exists.")