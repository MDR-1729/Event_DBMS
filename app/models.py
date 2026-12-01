import uuid
from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Event(models.Model):
    CATEGORY_CHOICES = [
        ("Technology", "Technology"),
        ("Business", "Business"),
        ("Music", "Music"),
        ("Education", "Education"),
        ("Arts", "Arts & Culture"),
        ("Sports", "Sports"),
        ("Other", "Other"),
    ]

    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="organized_events")
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="Other")
    description = models.TextField()
    venue = models.CharField(max_length=220)
    city = models.CharField(max_length=100)
    event_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField(blank=True, null=True)
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    capacity = models.PositiveIntegerField(default=100)
    image_url = models.URLField(blank=True)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["event_date", "start_time"]

    def __str__(self):
        return self.title

    @property
    def tickets_sold(self):
        return self.bookings.filter(status=Booking.STATUS_CONFIRMED).aggregate(
            total=models.Sum("quantity")
        )["total"] or 0

    @property
    def seats_left(self):
        return max(self.capacity - self.tickets_sold, 0)

    @property
    def is_upcoming(self):
        return self.event_date >= timezone.localdate()

    def get_absolute_url(self):
        return reverse("event_detail", kwargs={"slug": self.slug})


class Booking(models.Model):
    STATUS_CONFIRMED = "CONFIRMED"
    STATUS_CANCELLED = "CANCELLED"
    STATUS_CHOICES = [
        (STATUS_CONFIRMED, "Confirmed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="bookings")
    attendee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_bookings")
    booking_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    quantity = models.PositiveIntegerField(default=1)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_CONFIRMED)
    checked_in = models.BooleanField(default=False)
    booked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-booked_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name="booking_quantity_gte_1"),
        ]

    def __str__(self):
        return f"{self.event.title} — {self.attendee.username}"

    @property
    def short_code(self):
        return str(self.booking_code).split("-")[0].upper()
