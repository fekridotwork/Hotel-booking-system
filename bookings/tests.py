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

from rest_framework import status
from rest_framework.test import APITestCase

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.db import connection, connections
from django.test import TransactionTestCase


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

class BookingAPITests(APITestCase):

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

    def setUp(self):
        self.url = "/api/bookings/"

        self.data = {
            "user": self.user.pk,
            "beds": 2,
            "view": "sea",
            "check_in": self.check_in.isoformat(),
            "check_out": self.check_out.isoformat(),
        }

    def request_booking(self, **kwargs):
        data = self.data.copy()
        data.update(kwargs)

        return self.client.post(
            self.url,
            data,
            format="json",
        )

    def create_existing_booking(self):
        return Booking.objects.create(
            user=self.user,
            room=self.room,
            check_in=self.check_in,
            check_out=self.check_out,
        )

    def test_create_valid_booking(self):
        response = self.request_booking()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(response.data["room"], self.room.pk)
        self.assertEqual(response.data["user"], self.user.pk)
        self.assertEqual(Booking.objects.count(), 1)

        booking = Booking.objects.get(
            pk=response.data["id"]
        )

        self.assertEqual(booking.room, self.room)
        self.assertEqual(booking.user, self.user)
        self.assertEqual(booking.check_in, self.check_in)
        self.assertEqual(booking.check_out, self.check_out)

    def test_booking_with_nonexistent_user(self):
        response = self.request_booking(
            user=self.user.pk + 1000,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("user", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_with_invalid_beds(self):
        for beds in [0, 6]:
            with self.subTest(beds=beds):
                response = self.request_booking(beds=beds)

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )
                self.assertIn("beds", response.data)

        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_with_invalid_view(self):
        response = self.request_booking(view="city")

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("view", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_with_missing_fields(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        for field in [
            "user",
            "beds",
            "view",
            "check_in",
            "check_out",
        ]:
            self.assertIn(field, response.data)

        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_with_past_checkin(self):
        response = self.request_booking(
            check_in=(
                timezone.now() - timedelta(days=1)
            ).isoformat(),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("check_in", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_checkout_before_checkin(self):
        response = self.request_booking(
            check_out=(
                self.check_in - timedelta(days=1)
            ).isoformat(),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("check_out", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_equal_checkin_and_checkout(self):
        response = self.request_booking(
            check_out=self.check_in.isoformat(),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("check_out", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_with_invalid_datetime_format(self):
        response = self.request_booking(
            check_in="invalid-date",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("check_in", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_without_matching_room(self):
        response = self.request_booking(
            beds=5,
            view="mountain",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("detail", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_overlapping_booking(self):
        self.create_existing_booking()

        response = self.request_booking()

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn("detail", response.data)
        self.assertEqual(Booking.objects.count(), 1)

    def test_allocate_another_available_room(self):
        self.create_existing_booking()

        another_room = Room.objects.create(
            label="102",
            beds=2,
            view=Room.View.SEA,
        )

        response = self.request_booking()

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            response.data["room"],
            another_room.pk,
        )
        self.assertEqual(Booking.objects.count(), 2)

    def test_adjacent_booking(self):
        self.create_existing_booking()

        response = self.request_booking(
            check_in=self.check_out.isoformat(),
            check_out=(
                self.check_out + timedelta(days=2)
            ).isoformat(),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(response.data["room"], self.room.pk)
        self.assertEqual(Booking.objects.count(), 2)

    def test_room_is_read_only(self):
        another_room = Room.objects.create(
            label="102",
            beds=5,
            view=Room.View.MOUNTAIN,
        )

        response = self.request_booking(
            room=another_room.pk,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(response.data["room"], self.room.pk)

        booking = Booking.objects.get(
            pk=response.data["id"]
        )

        self.assertEqual(booking.room, self.room)

    def test_get_method_not_allowed(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

@skipUnless(
    connection.vendor == "postgresql",
    "Concurrency tests require PostgreSQL.",
)
class BookingConcurrencyTests(TransactionTestCase):

    def setUp(self):
        self.room = Room.objects.create(
            label="101",
            beds=2,
            view=Room.View.SEA,
        )

        self.check_in = timezone.now() + timedelta(days=5)
        self.check_out = self.check_in + timedelta(days=2)

    def run_concurrent_bookings(self, request_count):
        user_ids = [
            get_user_model().objects.create_user(
                username=f"user-{i}",
            ).pk
            for i in range(request_count)
        ]

        barrier = Barrier(request_count)

        def worker(user_id):
            try:
                user = get_user_model().objects.get(
                    pk=user_id,
                )

                barrier.wait(timeout=10)

                booking = create_booking(
                    user=user,
                    beds=2,
                    view=Room.View.SEA,
                    check_in=self.check_in,
                    check_out=self.check_out,
                )

                return ("success", booking.room_id)

            except NoAvailableRoomError:
                return ("failed", None)

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=request_count,
        ) as executor:
            results = list(
                executor.map(worker, user_ids)
            )

        return results

    def test_two_requests_for_one_room(self):
        results = self.run_concurrent_bookings(
            request_count=2,
        )

        successful = [
            result for result in results
            if result[0] == "success"
        ]

        failed = [
            result for result in results
            if result[0] == "failed"
        ]

        self.assertEqual(len(successful), 1)
        self.assertEqual(len(failed), 1)
        self.assertEqual(Booking.objects.count(), 1)

    def test_two_requests_for_two_rooms(self):
        Room.objects.create(
            label="102",
            beds=2,
            view=Room.View.SEA,
        )

        results = self.run_concurrent_bookings(
            request_count=2,
        )

        successful = [
            result for result in results
            if result[0] == "success"
        ]

        assigned_rooms = {
            result[1] for result in successful
        }

        self.assertEqual(len(successful), 2)
        self.assertEqual(len(assigned_rooms), 2)
        self.assertEqual(Booking.objects.count(), 2)

    def test_three_requests_for_two_rooms(self):
        Room.objects.create(
            label="102",
            beds=2,
            view=Room.View.SEA,
        )

        results = self.run_concurrent_bookings(
            request_count=3,
        )

        successful = [
            result for result in results
            if result[0] == "success"
        ]

        failed = [
            result for result in results
            if result[0] == "failed"
        ]

        assigned_rooms = {
            result[1] for result in successful
        }

        self.assertEqual(len(successful), 2)
        self.assertEqual(len(failed), 1)
        self.assertEqual(len(assigned_rooms), 2)
        self.assertEqual(Booking.objects.count(), 2)