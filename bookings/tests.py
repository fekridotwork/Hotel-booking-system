from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from rooms.models import Room
from .models import Booking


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