from decimal import Decimal
from io import BytesIO
from string import hexdigits
from uuid import UUID

import qrcode
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import CharField, Q, Sum, Count
from django.db.models.functions import Cast
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import EventForm, ProfileForm, RegistrationForm
from .models import Booking, Event


def home(request):
    featured_events = Event.objects.filter(is_published=True, event_date__gte=timezone.localdate())[:6]
    return render(request, "app/home.html", {"featured_events": featured_events})


def event_list(request):
    events = Event.objects.filter(is_published=True, event_date__gte=timezone.localdate())
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    if query:
        events = events.filter(Q(title__icontains=query) | Q(city__icontains=query) | Q(venue__icontains=query))
    if category:
        events = events.filter(category=category)
    return render(request, "app/event_list.html", {
        "events": events,
        "query": query,
        "selected_category": category,
        "categories": Event.CATEGORY_CHOICES,
    })


def event_detail(request, slug):
    event = get_object_or_404(Event, slug=slug, is_published=True)
    return render(request, "app/event_detail.html", {"event": event})


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your account has been created.")
        return redirect("dashboard")
    return render(request, "app/register.html", {"form": form})


@login_required
@require_POST
def book_event(request, event_id):
    quantity_raw = request.POST.get("quantity", "1")
    try:
        quantity = int(quantity_raw)
    except (TypeError, ValueError):
        messages.error(request, "Please enter a valid ticket quantity.")
        return redirect("event_list")
    if quantity < 1 or quantity > 10:
        messages.error(request, "You can book between 1 and 10 tickets at a time.")
        return redirect("event_list")

    with transaction.atomic():
        event = get_object_or_404(Event.objects.select_for_update(), pk=event_id, is_published=True)
        if event.event_date < timezone.localdate():
            messages.error(request, "This event has already taken place.")
            return redirect("event_detail", slug=event.slug)
        sold = event.bookings.filter(status=Booking.STATUS_CONFIRMED).aggregate(total=Sum("quantity"))["total"] or 0
        if sold + quantity > event.capacity:
            messages.error(request, "Sorry, there are not enough tickets available.")
            return redirect("event_detail", slug=event.slug)
        booking = Booking.objects.create(
            event=event,
            attendee=request.user,
            quantity=quantity,
            total_amount=event.ticket_price * Decimal(quantity),
        )
    messages.success(request, "Your booking is confirmed. Your ticket is ready.")
    return redirect("ticket_detail", booking_id=booking.pk)


@login_required
@require_POST
def cancel_booking(request, booking_id):
    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=booking_id,
            attendee=request.user,
        )
        if booking.status != Booking.STATUS_CONFIRMED:
            messages.error(request, "This booking has already been cancelled.")
        elif booking.checked_in:
            messages.error(request, "Tickets that have been checked in cannot be cancelled.")
        else:
            booking.status = Booking.STATUS_CANCELLED
            booking.save(update_fields=["status"])
            messages.success(request, "Your booking has been cancelled.")
    return redirect("dashboard")


@login_required
def dashboard(request):
    bookings = Booking.objects.filter(attendee=request.user).select_related("event")
    organized = Event.objects.filter(organizer=request.user)
    context = {
        "bookings": bookings,
        "organized_events": organized[:6],
        "booking_count": bookings.count(),
        "event_count": organized.count(),
        "confirmed_count": bookings.filter(status=Booking.STATUS_CONFIRMED).count(),
        "cancelled_count": bookings.filter(status=Booking.STATUS_CANCELLED).count(),
    }
    return render(request, "app/dashboard.html", context)


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile details have been updated.")
        return redirect("dashboard")
    return render(request, "app/profile_form.html", {"form": form})


@login_required
def event_create(request):
    form = EventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.organizer = request.user
        event.save()
        messages.success(request, "Your event has been created.")
        return redirect("dashboard")
    return render(request, "app/event_form.html", {"form": form, "page_title": "Create an event"})


@login_required
def event_update(request, pk):
    event = get_object_or_404(Event, pk=pk, organizer=request.user)
    form = EventForm(request.POST or None, instance=event)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Event details have been updated.")
        return redirect("dashboard")
    return render(request, "app/event_form.html", {"form": form, "page_title": "Edit event"})


@login_required
@require_POST
def event_delete(request, pk):
    event = get_object_or_404(Event, pk=pk, organizer=request.user)
    event.delete()
    messages.success(request, "Event deleted.")
    return redirect("dashboard")


@login_required
def ticket_detail(request, booking_id):
    booking = get_object_or_404(Booking.objects.select_related("event", "attendee"), pk=booking_id)
    if booking.attendee_id != request.user.id and booking.event.organizer_id != request.user.id and not request.user.is_staff:
        return HttpResponseForbidden("You do not have permission to view this ticket.")
    return render(request, "app/ticket.html", {"booking": booking})


@login_required
def ticket_qr(request, booking_id):
    booking = get_object_or_404(Booking.objects.select_related("event"), pk=booking_id)
    if booking.attendee_id != request.user.id and booking.event.organizer_id != request.user.id and not request.user.is_staff:
        return HttpResponseForbidden("You do not have permission to view this ticket.")
    verify_url = request.build_absolute_uri(
        f"/organizer/check-in/{booking.booking_code}/"
    )
    image = qrcode.make(verify_url)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return HttpResponse(buffer.getvalue(), content_type="image/png")


@login_required
def check_in(request):
    if request.method == "POST":
        code = request.POST.get("booking_code", "").strip()
        booking = None
        try:
            booking_code = UUID(code)
        except ValueError:
            if len(code) == 8 and all(character in hexdigits for character in code):
                matches = list(
                    Booking.objects.select_related("event")
                    .annotate(code_text=Cast("booking_code", CharField()))
                    .filter(code_text__istartswith=code)[:2]
                )
                if len(matches) > 1:
                    messages.error(
                        request,
                        "This short code matches more than one ticket. Please use the full booking reference.",
                    )
                    return redirect("check_in")
                if matches:
                    booking = matches[0]
            else:
                messages.error(
                    request,
                    "Enter the full booking reference or the 8-character ticket code.",
                )
                return redirect("check_in")
        else:
            booking = Booking.objects.select_related("event").filter(
                booking_code=booking_code
            ).first()

        if booking is None:
            messages.error(request, "Ticket code not found.")
            return redirect("check_in")
        if booking.event.organizer_id != request.user.id and not request.user.is_staff:
            return HttpResponseForbidden("Only the event organizer can verify this ticket.")
        return redirect("verify_ticket", booking_code=booking.booking_code)
    return render(request, "app/check_in.html")


@login_required
def verify_ticket(request, booking_code):
    booking = get_object_or_404(Booking.objects.select_related("event", "attendee"), booking_code=booking_code)
    if booking.event.organizer_id != request.user.id and not request.user.is_staff:
        return HttpResponseForbidden("Only the event organizer can verify this ticket.")
    if request.method == "POST":
        if booking.status != Booking.STATUS_CONFIRMED:
            messages.error(request, "This booking is not active.")
        elif booking.checked_in:
            messages.warning(request, "This ticket has already been checked in.")
        else:
            booking.checked_in = True
            booking.save(update_fields=["checked_in"])
            messages.success(request, "Ticket verified. Attendee checked in successfully.")
        return redirect("verify_ticket", booking_code=booking.booking_code)
    return render(request, "app/verify_ticket.html", {"booking": booking})
