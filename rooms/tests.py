from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking
from .models import Room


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