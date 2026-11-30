from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from rooms.models import Room
from .models import Booking

from .services import (
    create_booking,
    has_overlapping_booking,
    NoAvailableRoomError,
)


class BookingModelTests(TestCase):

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

        cls.check_in = timezone.now() + timedelta(days=1)
        cls.check_out = cls.check_in + timedelta(days=2)

    def create_booking(self):
        return Booking.objects.create(
            user=self.user,
            room=self.room,
            check_in=self.check_in,
            check_out=self.check_out,
        )

    def test_create_valid_booking(self):
        booking = self.create_booking()

        booking.refresh_from_db()

        self.assertIsNotNone(booking.pk)
        self.assertEqual(booking.user, self.user)
        self.assertEqual(booking.room, self.room)
        self.assertEqual(booking.check_in, self.check_in)
        self.assertEqual(booking.check_out, self.check_out)

    def test_checkout_before_checkin(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Booking.objects.create(
                    user=self.user,
                    room=self.room,
                    check_in=self.check_in,
                    check_out=self.check_in - timedelta(days=1),
                )

    def test_equal_checkin_and_checkout(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Booking.objects.create(
                    user=self.user,
                    room=self.room,
                    check_in=self.check_in,
                    check_out=self.check_in,
                )

    def test_protect_room_deletion(self):
        self.create_booking()

        with self.assertRaises(ProtectedError):
            self.room.delete()

        self.assertTrue(
            Room.objects.filter(pk=self.room.pk).exists()
        )

    def test_protect_user_deletion(self):
        self.create_booking()

        with self.assertRaises(ProtectedError):
            self.user.delete()

        self.assertTrue(
            get_user_model().objects.filter(
                pk=self.user.pk
            ).exists()
        )

    def test_room_reverse_relationship(self):
        booking = self.create_booking()

        self.assertIn(
            booking,
            self.room.bookings.all(),
        )

    def test_user_reverse_relationship(self):
        booking = self.create_booking()

        self.assertIn(
            booking,
            self.user.bookings.all(),
        )

    def test_booking_string_representation(self):
        booking = self.create_booking()

        self.assertEqual(
            str(booking),
            f"Booking {booking.pk} - {self.room.label}",
        )

class BookingServiceTests(TestCase):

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

        cls.check_in = timezone.now() + timedelta(days=5)
        cls.check_out = cls.check_in + timedelta(days=2)

    def create_existing_booking(self):
        return Booking.objects.create(
            user=self.user,
            room=self.room,
            check_in=self.check_in,
            check_out=self.check_out,
        )

    def request_booking(self, **kwargs):
        data = {
            "user": self.user,
            "beds": 2,
            "view": Room.View.SEA,
            "check_in": self.check_in,
            "check_out": self.check_out,
        }

        data.update(kwargs)

        return create_booking(**data)

    # -------------------------
    # Overlap detection tests
    # -------------------------

    def test_no_overlap_without_bookings(self):
        self.assertFalse(
            has_overlapping_booking(
                self.room,
                self.check_in,
                self.check_out,
            )
        )

    def test_overlapping_date_ranges(self):
        self.create_existing_booking()

        cases = [
            (
                "partial_before",
                self.check_in - timedelta(days=1),
                self.check_in + timedelta(days=1),
            ),
            (
                "partial_after",
                self.check_out - timedelta(days=1),
                self.check_out + timedelta(days=1),
            ),
            (
                "inside",
                self.check_in + timedelta(hours=1),
                self.check_out - timedelta(hours=1),
            ),
            (
                "contains",
                self.check_in - timedelta(days=1),
                self.check_out + timedelta(days=1),
            ),
            (
                "exact_match",
                self.check_in,
                self.check_out,
            ),
        ]

        for name, check_in, check_out in cases:
            with self.subTest(case=name):
                self.assertTrue(
                    has_overlapping_booking(
                        self.room,
                        check_in,
                        check_out,
                    )
                )

    def test_non_overlapping_date_ranges(self):
        self.create_existing_booking()

        cases = [
            (
                "before",
                self.check_in - timedelta(days=2),
                self.check_in - timedelta(days=1),
            ),
            (
                "after",
                self.check_out + timedelta(days=1),
                self.check_out + timedelta(days=2),
            ),
            (
                "adjacent_before",
                self.check_in - timedelta(days=1),
                self.check_in,
            ),
            (
                "adjacent_after",
                self.check_out,
                self.check_out + timedelta(days=1),
            ),
        ]

        for name, check_in, check_out in cases:
            with self.subTest(case=name):
                self.assertFalse(
                    has_overlapping_booking(
                        self.room,
                        check_in,
                        check_out,
                    )
                )

    def test_booking_in_another_room_does_not_overlap(self):
        another_room = Room.objects.create(
            label="102",
            beds=2,
            view=Room.View.SEA,
        )

        Booking.objects.create(
            user=self.user,
            room=another_room,
            check_in=self.check_in,
            check_out=self.check_out,
        )

        self.assertFalse(
            has_overlapping_booking(
                self.room,
                self.check_in,
                self.check_out,
            )
        )

    # -------------------------
    # Room allocation tests
    # -------------------------

    def test_create_booking_successfully(self):
        booking = self.request_booking()

        self.assertIsNotNone(booking.pk)
        self.assertEqual(booking.room, self.room)
        self.assertEqual(booking.user, self.user)
        self.assertEqual(booking.check_in, self.check_in)
        self.assertEqual(booking.check_out, self.check_out)
        self.assertEqual(Booking.objects.count(), 1)

    def test_no_room_with_matching_beds(self):
        with self.assertRaises(NoAvailableRoomError):
            self.request_booking(beds=3)

        self.assertEqual(Booking.objects.count(), 0)

    def test_no_room_with_matching_view(self):
        with self.assertRaises(NoAvailableRoomError):
            self.request_booking(
                view=Room.View.MOUNTAIN,
            )

        self.assertEqual(Booking.objects.count(), 0)

    def test_room_capacity_must_match_exactly(self):
        with self.assertRaises(NoAvailableRoomError):
            self.request_booking(beds=1)

        self.assertEqual(Booking.objects.count(), 0)

    def test_no_available_room_due_to_overlap(self):
        self.create_existing_booking()

        with self.assertRaises(NoAvailableRoomError):
            self.request_booking()

        self.assertEqual(Booking.objects.count(), 1)

    def test_allocate_another_available_room(self):
        self.create_existing_booking()

        another_room = Room.objects.create(
            label="102",
            beds=2,
            view=Room.View.SEA,
        )

        booking = self.request_booking()

        self.assertEqual(booking.room, another_room)
        self.assertEqual(Booking.objects.count(), 2)

    def test_allocate_first_available_room_by_id(self):
        Room.objects.create(
            label="102",
            beds=2,
            view=Room.View.SEA,
        )

        booking = self.request_booking()

        self.assertEqual(booking.room, self.room)

    def test_allocate_room_with_non_overlapping_booking(self):
        self.create_existing_booking()

        booking = self.request_booking(
            check_in=self.check_out + timedelta(days=1),
            check_out=self.check_out + timedelta(days=3),
        )

        self.assertEqual(booking.room, self.room)
        self.assertEqual(Booking.objects.count(), 2)

    def test_allocate_room_with_adjacent_booking(self):
        self.create_existing_booking()

        booking = self.request_booking(
            check_in=self.check_out,
            check_out=self.check_out + timedelta(days=2),
        )

        self.assertEqual(booking.room, self.room)
        self.assertEqual(Booking.objects.count(), 2)