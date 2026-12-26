from django.urls import path
from . import views

app_name = "parser_matcher"

urlpatterns = [
    path("recommendations/", views.recommended_jobs_view, name="recommendations"),
]