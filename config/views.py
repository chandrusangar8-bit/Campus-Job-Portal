from django.shortcuts import render
from django.urls import NoReverseMatch, reverse


def _safe_reverse(names, fallback):
    for name in names:
        try:
            return reverse(name)
        except NoReverseMatch:
            continue
    return fallback


def home(request):
    context = {
        "login_url": _safe_reverse(["accounts:login", "login"], "/accounts/login/"),
        "register_url": _safe_reverse(["accounts:register", "register"], "/accounts/register/"),
        "jobs_url": _safe_reverse(
            ["jobs:list", "jobs:job_list", "jobs:index", "jobs:home"],
            "/jobs/",
        ),
        "search_url": _safe_reverse(
            ["search_engine:search", "search_engine:index", "jobs:list", "jobs:index"],
            "/jobs/",
        ),
    }
    return render(request, "home.html", context)