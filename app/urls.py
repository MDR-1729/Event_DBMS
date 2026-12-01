from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("events/", views.event_list, name="event_list"),
    path("events/<slug:slug>/", views.event_detail, name="event_detail"),
    path("events/<int:event_id>/book/", views.book_event, name="book_event"),
    path("bookings/<int:booking_id>/cancel/", views.cancel_booking, name="cancel_booking"),
    path("accounts/register/", views.register, name="register"),
    path("account/profile/", views.profile_edit, name="profile_edit"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("organizer/events/create/", views.event_create, name="event_create"),
    path("organizer/events/<int:pk>/edit/", views.event_update, name="event_update"),
    path("organizer/events/<int:pk>/delete/", views.event_delete, name="event_delete"),
    path("bookings/<int:booking_id>/ticket/", views.ticket_detail, name="ticket_detail"),
    path("bookings/<int:booking_id>/qr.png", views.ticket_qr, name="ticket_qr"),
    path("organizer/check-in/", views.check_in, name="check_in"),
    path("organizer/check-in/<uuid:booking_code>/", views.verify_ticket, name="verify_ticket"),
]
