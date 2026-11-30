from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking
from .models import Room

from .services import (
    update_room,
    delete_room,
    RoomUpdateConflictError,
    RoomDeleteConflictError,
)


class RoomModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.room = Room.objects.create(
            label="101",
            beds=2,
            view=Room.View.SEA,
        )

        cls.user = get_user_model().objects.create_user(
            username="testuser",
        )

    def test_create_valid_room(self):
        self.room.refresh_from_db()

        self.assertIsNotNone(self.room.pk)
        self.assertEqual(self.room.label, "101")
        self.assertEqual(self.room.beds, 2)
        self.assertEqual(self.room.view, Room.View.SEA)

    def test_duplicate_room_label(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Room.objects.create(
                    label="101",
                    beds=3,
                    view=Room.View.MOUNTAIN,
                )

    def test_invalid_room_beds(self):
        for beds in [0, 6]:
            with self.subTest(beds=beds):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Room.objects.create(
                            label="102",
                            beds=beds,
                            view=Room.View.SEA,
                        )

    def test_valid_room_bed_boundaries(self):
        for beds in [1, 5]:
            with self.subTest(beds=beds):
                room = Room.objects.create(
                    label=f"Room-{beds}",
                    beds=beds,
                    view=Room.View.SEA,
                )

                self.assertEqual(room.beds, beds)

    def test_invalid_room_view(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Room.objects.create(
                    label="104",
                    beds=2,
                    view="city",
                )

    def test_valid_room_views(self):
        for view in ["sea", "mountain", "yard"]:
            with self.subTest(view=view):
                room = Room.objects.create(
                    label=f"Room-{view}",
                    beds=2,
                    view=view,
                )

                self.assertEqual(room.view, view)

    def test_room_string_representation(self):
        self.assertEqual(str(self.room), "101")

    def test_room_without_bookings(self):
        self.assertFalse(self.room.has_active_bookings())

    def test_room_with_past_booking(self):
        now = timezone.now()

        Booking.objects.create(
            room=self.room,
            user=self.user,
            check_in=now - timedelta(days=3),
            check_out=now - timedelta(days=1),
        )

        self.assertFalse(self.room.has_active_bookings())

    def test_room_with_current_booking(self):
        now = timezone.now()

        Booking.objects.create(
            room=self.room,
            user=self.user,
            check_in=now - timedelta(days=1),
            check_out=now + timedelta(days=1),
        )

        self.assertTrue(self.room.has_active_bookings())

    def test_room_with_future_booking(self):
        now = timezone.now()

        Booking.objects.create(
            room=self.room,
            user=self.user,
            check_in=now + timedelta(days=1),
            check_out=now + timedelta(days=3),
        )

        self.assertTrue(self.room.has_active_bookings())

class RoomServiceTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.room = Room.objects.create(
            label="101",
            beds=2,
            view=Room.View.SEA,
        )

        cls.user = get_user_model().objects.create_user(
            username="testuser",
        )

    def create_future_booking(self):
        now = timezone.now()

        return Booking.objects.create(
            room=self.room,
            user=self.user,
            check_in=now + timedelta(days=1),
            check_out=now + timedelta(days=3),
        )

    def create_past_booking(self):
        now = timezone.now()

        return Booking.objects.create(
            room=self.room,
            user=self.user,
            check_in=now - timedelta(days=3),
            check_out=now - timedelta(days=1),
        )

    def test_update_room_without_bookings(self):
        update_room(
            room_id=self.room.pk,
            validated_data={
                "label": "102",
                "beds": 3,
                "view": Room.View.MOUNTAIN,
            },
        )

        self.room.refresh_from_db()

        self.assertEqual(self.room.label, "102")
        self.assertEqual(self.room.beds, 3)
        self.assertEqual(self.room.view, Room.View.MOUNTAIN)

    def test_partial_room_update(self):
        update_room(
            room_id=self.room.pk,
            validated_data={"label": "102"},
        )

        self.room.refresh_from_db()

        self.assertEqual(self.room.label, "102")
        self.assertEqual(self.room.beds, 2)
        self.assertEqual(self.room.view, Room.View.SEA)

    def test_update_label_with_active_booking(self):
        self.create_future_booking()

        update_room(
            room_id=self.room.pk,
            validated_data={"label": "102"},
        )

        self.room.refresh_from_db()

        self.assertEqual(self.room.label, "102")

    def test_update_beds_with_active_booking(self):
        self.create_future_booking()

        with self.assertRaises(RoomUpdateConflictError):
            update_room(
                room_id=self.room.pk,
                validated_data={"beds": 3},
            )

        self.room.refresh_from_db()

        self.assertEqual(self.room.beds, 2)

    def test_update_view_with_active_booking(self):
        self.create_future_booking()

        with self.assertRaises(RoomUpdateConflictError):
            update_room(
                room_id=self.room.pk,
                validated_data={"view": Room.View.MOUNTAIN},
            )

        self.room.refresh_from_db()

        self.assertEqual(self.room.view, Room.View.SEA)

    def test_update_room_with_past_booking(self):
        self.create_past_booking()

        update_room(
            room_id=self.room.pk,
            validated_data={
                "beds": 3,
                "view": Room.View.MOUNTAIN,
            },
        )

        self.room.refresh_from_db()

        self.assertEqual(self.room.beds, 3)
        self.assertEqual(self.room.view, Room.View.MOUNTAIN)

    def test_update_unchanged_fields_with_active_booking(self):
        self.create_future_booking()

        update_room(
            room_id=self.room.pk,
            validated_data={
                "beds": 2,
                "view": Room.View.SEA,
            },
        )

        self.room.refresh_from_db()

        self.assertEqual(self.room.beds, 2)
        self.assertEqual(self.room.view, Room.View.SEA)

    def test_delete_room_without_bookings(self):
        room_id = self.room.pk

        delete_room(room_id=room_id)

        self.assertFalse(
            Room.objects.filter(pk=room_id).exists()
        )

    def test_delete_room_with_active_booking(self):
        self.create_future_booking()

        with self.assertRaises(RoomDeleteConflictError):
            delete_room(room_id=self.room.pk)

        self.assertTrue(
            Room.objects.filter(pk=self.room.pk).exists()
        )

    def test_delete_room_with_past_booking(self):
        self.create_past_booking()

        with self.assertRaises(RoomDeleteConflictError):
            delete_room(room_id=self.room.pk)

        self.assertTrue(
            Room.objects.filter(pk=self.room.pk).exists()
        )

    def test_update_nonexistent_room(self):
        with self.assertRaises(Room.DoesNotExist):
            update_room(
                room_id=self.room.pk + 1000,
                validated_data={"label": "102"},
            )

    def test_delete_nonexistent_room(self):
        with self.assertRaises(Room.DoesNotExist):
            delete_room(room_id=self.room.pk + 1000)