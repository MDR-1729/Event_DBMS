from django.contrib import admin
from .models import Event, Booking


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "organizer", "category", "event_date", "city", "is_published")
    list_filter = ("category", "is_published", "event_date")
    search_fields = ("title", "venue", "city", "organizer__username")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("short_code", "event", "attendee", "quantity", "total_amount", "status", "checked_in")
    list_filter = ("status", "checked_in", "booked_at")
    search_fields = ("event__title", "attendee__username", "booking_code")
    readonly_fields = ("booking_code", "booked_at")
