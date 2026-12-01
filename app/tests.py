from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Booking, Event


class AuthenticationLayoutTests(TestCase):
    def test_login_and_registration_render_responsive_field_groups(self):
        expected_password_toggles = {"login": 1, "register": 2}
        for page, toggle_count in expected_password_toggles.items():
            with self.subTest(page=page):
                response = self.client.get(reverse(page))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'class="auth-field"')
                self.assertContains(response, 'class="password-toggle"', count=toggle_count)
                if page == "register":
                    for field_id in ("id_email", "id_first_name", "id_last_name"):
                        self.assertContains(response, f'id="{field_id}"')

    def test_registration_saves_email_and_name_fields(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "new-attendee",
                "email": "new.attendee@example.com",
                "first_name": "New",
                "last_name": "Attendee",
                "password1": "S3cure-Moonstone!47",
                "password2": "S3cure-Moonstone!47",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        user = get_user_model().objects.get(username="new-attendee")
        self.assertEqual(user.email, "new.attendee@example.com")
        self.assertEqual(user.first_name, "New")
        self.assertEqual(user.last_name, "Attendee")


class ProfileUpdateTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="profile-attendee",
            password="test-password",
        )
        self.url = reverse("profile_edit")

    def test_attendee_can_update_email_and_names(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {
                "email": "attendee@example.com",
                "first_name": "Avery",
                "last_name": "Taylor",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "attendee@example.com")
        self.assertEqual(self.user.first_name, "Avery")
        self.assertEqual(self.user.last_name, "Taylor")

    def test_profile_edit_requires_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f"{reverse('login')}?next={self.url}")


class TicketVerificationTests(TestCase):
    def setUp(self):
        self.organizer = get_user_model().objects.create_user(
            username="organizer",
            password="test-password",
        )
        self.attendee = get_user_model().objects.create_user(
            username="attendee",
            password="test-password",
        )
        self.event = Event.objects.create(
            organizer=self.organizer,
            title="Test event",
            slug="test-event",
            category="Other",
            description="Test event description",
            venue="Test venue",
            city="Test city",
            event_date=timezone.localdate(),
            start_time="10:00",
            capacity=10,
        )
        self.booking = Booking.objects.create(
            event=self.event,
            attendee=self.attendee,
            quantity=1,
            total_amount=0,
            status=Booking.STATUS_CANCELLED,
        )
        self.client.force_login(self.organizer)
        self.url = reverse(
            "verify_ticket",
            kwargs={"booking_code": self.booking.booking_code},
        )

    def test_cancelled_booking_is_not_shown_as_valid(self):
        response = self.client.get(self.url)

        self.assertContains(response, "Cancelled booking")
        self.assertNotContains(response, "Valid booking")

    def test_cancelled_booking_cannot_be_checked_in(self):
        response = self.client.post(self.url)

        self.booking.refresh_from_db()
        self.assertFalse(self.booking.checked_in)
        self.assertRedirects(response, self.url)

    def test_dashboard_keeps_cancelled_booking_in_history(self):
        self.client.force_login(self.attendee)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Cancelled")
        self.assertContains(response, "View cancellation")
        self.assertNotContains(response, "Cancel booking")

    def test_cancelled_ticket_is_not_presented_as_entry_pass(self):
        self.client.force_login(self.attendee)
        ticket_url = reverse("ticket_detail", kwargs={"booking_id": self.booking.pk})

        response = self.client.get(ticket_url)

        self.assertContains(response, "no longer valid for entry")
        self.assertContains(response, str(self.booking.booking_code))
        self.assertNotContains(
            response,
            reverse("ticket_qr", kwargs={"booking_id": self.booking.pk}),
        )

    def test_check_in_accepts_ticket_short_code(self):
        response = self.client.post(
            reverse("check_in"),
            {"booking_code": self.booking.short_code},
        )

        self.assertRedirects(response, self.url)

    def test_check_in_accepts_full_booking_reference(self):
        response = self.client.post(
            reverse("check_in"),
            {"booking_code": str(self.booking.booking_code)},
        )

        self.assertRedirects(response, self.url)

    def test_check_in_rejects_malformed_code_without_server_error(self):
        response = self.client.post(
            reverse("check_in"),
            {"booking_code": "not-a-code"},
            follow=True,
        )

        self.assertContains(
            response,
            "Enter the full booking reference or the 8-character ticket code.",
        )


class BookingCancellationTests(TestCase):
    def setUp(self):
        self.organizer = get_user_model().objects.create_user(
            username="cancellation-organizer",
            password="test-password",
        )
        self.attendee = get_user_model().objects.create_user(
            username="cancellation-attendee",
            password="test-password",
        )
        event = Event.objects.create(
            organizer=self.organizer,
            title="Cancellation test event",
            slug="cancellation-test-event",
            category="Other",
            description="Test event description",
            venue="Test venue",
            city="Test city",
            event_date=timezone.localdate(),
            start_time="10:00",
            capacity=10,
        )
        self.booking = Booking.objects.create(
            event=event,
            attendee=self.attendee,
            quantity=1,
            total_amount=0,
        )
        self.url = reverse("cancel_booking", kwargs={"booking_id": self.booking.pk})

    def test_attendee_can_cancel_their_own_booking(self):
        self.client.force_login(self.attendee)

        response = self.client.post(self.url)

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.STATUS_CANCELLED)
        self.assertEqual(self.booking.event.seats_left, 10)
        self.assertRedirects(response, reverse("dashboard"))

    def test_checked_in_booking_cannot_be_cancelled(self):
        self.booking.checked_in = True
        self.booking.save(update_fields=["checked_in"])
        self.client.force_login(self.attendee)

        response = self.client.post(self.url)

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.STATUS_CONFIRMED)
        self.assertRedirects(response, reverse("dashboard"))

    def test_dashboard_shows_cancellation_only_when_allowed(self):
        self.client.force_login(self.attendee)
        dashboard_url = reverse("dashboard")

        response = self.client.get(dashboard_url)

        self.assertContains(response, "Cancel booking")
        self.assertContains(response, self.url)

        self.booking.checked_in = True
        self.booking.save(update_fields=["checked_in"])
        response = self.client.get(dashboard_url)

        self.assertNotContains(response, "Cancel booking")

    def test_attendee_cannot_cancel_another_users_booking(self):
        other_attendee = get_user_model().objects.create_user(
            username="other-attendee",
            password="test-password",
        )
        self.client.force_login(other_attendee)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 404)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.STATUS_CONFIRMED)
