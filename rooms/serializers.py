from datetime import timezone

from rest_framework import serializers

from .models import Room


class RoomSerializer(serializers.ModelSerializer):

    class Meta:
        model = Room
        fields = ("id", "label", "beds", "view")
        read_only_fields = ("id",)
    
    from django.utils import timezone
from rest_framework import serializers

from .models import Room


class RoomSerializer(serializers.ModelSerializer):

    class Meta:
        model = Room
        fields = ("id", "label", "beds", "view")
        read_only_fields = ("id",)

    def validate(self, attrs):
        if self.instance is None:
            return attrs

        room = self.instance

        beds_changed = attrs.get("beds", room.beds) != room.beds
        view_changed = attrs.get("view", room.view) != room.view

        if beds_changed or view_changed:
            has_active_bookings = room.bookings.filter(
                check_out__gt=timezone.now()
            ).exists()

            if has_active_bookings:
                raise serializers.ValidationError(
                    "Cannot change room capacity or view "
                    "while it has current or future bookings."
                )

        return attrs