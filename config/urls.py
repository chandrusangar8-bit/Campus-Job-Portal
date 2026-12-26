from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from config import views as config_views

urlpatterns = [
    path("", config_views.home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("jobs/", include("jobs.urls")),
    path("interviews/", include("interviews_notify.urls")),
    path("matcher/", include("parser_matcher.urls")),
    path(
        "favicon.ico",
        RedirectView.as_view(url="/static/images/favicon.png?v=3", permanent=False),
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)