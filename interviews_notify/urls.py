from django.urls import path
from . import views

app_name = "interviews_notify"

urlpatterns = [
    path("schedule/<int:application_id>/", views.schedule_interview_view, name="schedule"),
    path("list/", views.interviews_list_view, name="interviews_list"),
    path("conduct/", views.conduct_interview_view, name="conduct_interview"),
    path("conduct/<int:interview_id>/delete/", views.delete_interview_conduct_view, name="delete_conduct"),
    path("notifications/", views.notifications_view, name="notifications"),
    path("notifications/<int:notification_id>/reply/", views.reply_notification_view, name="reply_notification"),
]