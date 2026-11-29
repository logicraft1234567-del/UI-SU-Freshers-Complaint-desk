from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("", views.home, name="home"),
    path("guide/", views.guide, name="guide"),
    path("assistant/", views.assistant, name="assistant"),
    path("assistant/ask/", views.assistant_ask, name="assistant_ask"),
    path("announcements/", views.announcements, name="announcements"),
    path("announcements/<int:pk>/", views.announcement_detail, name="announcement"),
    path("map/", views.campus_map, name="map"),
    path("directory/", views.directory, name="directory"),
    path("feedback/", views.feedback, name="feedback"),
    path("privacy/", views.privacy, name="privacy"),
    path("contact/", views.contact, name="contact"),
    path("media/tour.mp4", views.tour_video, name="tour_video"),
]
