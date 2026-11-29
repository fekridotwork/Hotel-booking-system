from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from .models import Room
from .serializers import RoomSerializer
from .services import delete_room, RoomDeleteConflictError


class RoomViewSet(viewsets.ModelViewSet):
    queryset = Room.objects.all().order_by("id")
    serializer_class = RoomSerializer

    def destroy(self, request, *args, **kwargs):
        room = self.get_object()

        try:
            delete_room(room_id=room.pk)

        except (RoomDeleteConflictError, ProtectedError):
            return Response(
                {"detail": "Cannot delete a room with existing bookings."},
                status=status.HTTP_409_CONFLICT,
            )

        except Room.DoesNotExist as exc:
            raise NotFound("Room no longer exists.") from exc

        return Response(status=status.HTTP_204_NO_CONTENT)