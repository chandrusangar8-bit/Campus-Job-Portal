from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from interviews_notify.models import InterviewSchedule
from jobs.models import Application, JobPost
from .cloudinary_utils import upload_to_cloudinary
from .forms import EmployerProfileForm, RegisterForm, StudentProfileForm
from .models import EmployerProfile, StudentProfile

EMPLOYER_ROLES = {"employer", "employee", "recruiter", "company"}


def _normalize_role(raw_role):
    role = (raw_role or "").strip().lower()
    if role in EMPLOYER_ROLES:
        return "employer"
    return "student"


def _resolve_login_backend():
    backends = getattr(settings, "AUTHENTICATION_BACKENDS", None) or []
    if backends:
        return backends[0]
    return "django.contrib.auth.backends.ModelBackend"


@method_decorator(never_cache, name="dispatch")
class PortalLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = False

    def dispatch(self, request, *args, **kwargs):
        if request.method == "GET" and request.user.is_authenticated:
            logout(request)
            request.session.flush()
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["home_url"] = getattr(settings, "HOME_URL", "/")
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Logged in successfully.")
        return response

    def get_success_url(self):
        return "/accounts/dashboard/"


@never_cache
def register_view(request):
    home_url = getattr(settings, "HOME_URL", "/")

    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            raw_role = request.POST.get("role") or form.cleaned_data.get("role")
            selected_role = _normalize_role(raw_role)
            full_name = (form.cleaned_data.get("full_name") or "").strip()

            user = form.save(commit=False)
            if hasattr(user, "role"):
                user.role = selected_role
            user.save()
            if hasattr(form, "save_m2m"):
                form.save_m2m()

            display_name = full_name or user.username

            if selected_role == "employer":
                company_name = (
                    form.cleaned_data.get("company_name") or f"{display_name} Company"
                ).strip()
                try:
                    employer, created = EmployerProfile.objects.get_or_create(
                        user=user,
                        defaults={
                            "company_name": company_name,
                            "industry": "Technology",
                            "location": "India",
                        },
                    )
                    if not created and company_name and not employer.company_name:
                        employer.company_name = company_name
                        employer.save(update_fields=["company_name"])
                except IntegrityError:
                    pass
                role_label = "Employer"
            else:
                try:
                    student, created = StudentProfile.objects.get_or_create(
                        user=user,
                        defaults={"full_name": display_name},
                    )
                    if not created and display_name and not student.full_name:
                        student.full_name = display_name
                        student.save(update_fields=["full_name"])
                except IntegrityError:
                    pass
                role_label = "Student"

            backend = getattr(user, "backend", None) or _resolve_login_backend()
            login(request, user, backend=backend)
            messages.success(request, f"Registered successfully as {role_label}.")
            return redirect("accounts:dashboard")
    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form, "home_url": home_url},
    )


def _resolve_employer_owner_lookup(model_cls, prefix=""):
    field_names = {f.name for f in model_cls._meta.get_fields()}
    if "employer" not in field_names:
        return None
    employer_field = next(f for f in model_cls._meta.get_fields() if f.name == "employer")
    related_model = getattr(employer_field, "related_model", None)
    base_key = f"{prefix}employer" if prefix else "employer"
    if related_model and any(f.name == "user" for f in related_model._meta.get_fields()):
        return f"{base_key}__user"
    return base_key


@login_required
@never_cache
def dashboard_view(request):
    user = request.user
    role = _normalize_role(getattr(user, "role", None))
    home_url = getattr(settings, "HOME_URL", "/")

    # Fallback if user.role wasn't set properly earlier, but EmployerProfile exists
    if (
        role != "employer"
        and EmployerProfile.objects.filter(user=user).exists()
        and not StudentProfile.objects.filter(user=user).exists()
    ):
        role = "employer"
        if hasattr(user, "role") and user.role != "employer":
            user.role = "employer"
            user.save(update_fields=["role"])

    if role == "employer":
        try:
            employer, _ = EmployerProfile.objects.get_or_create(
                user=user,
                defaults={
                    "company_name": user.username,
                    "industry": "Technology",
                    "location": "India",
                },
            )
        except IntegrityError:
            employer = EmployerProfile.objects.filter(user=user).first()

        if request.method == "POST":
            form = EmployerProfileForm(request.POST, request.FILES, instance=employer)
            if form.is_valid():
                profile = form.save(commit=False)
                photo_file = request.FILES.get("profile_photo")
                if photo_file:
                    profile.profile_photo_url = upload_to_cloudinary(
                        photo_file,
                        folder="campus_portal/avatars/employers",
                        resource_type="image",
                    )
                    profile.profile_photo = None
                profile.save()
                form.save_m2m()
                messages.success(request, "Company profile updated.")
                return redirect("accounts:dashboard")
        else:
            form = EmployerProfileForm(instance=employer)

        job_owner_key = _resolve_employer_owner_lookup(JobPost)
        jobs_qs = (
            JobPost.objects.filter(**{job_owner_key: user}).order_by("-id")
            if job_owner_key
            else JobPost.objects.none()
        )

        app_job_owner_key = _resolve_employer_owner_lookup(JobPost, prefix="job__")
        apps_qs = (
            Application.objects.filter(**{app_job_owner_key: user})
            .select_related("student", "job")
            .order_by("-id")
            if app_job_owner_key
            else Application.objects.none()
        )

        int_owner_key = _resolve_employer_owner_lookup(
            InterviewSchedule, prefix="application__job__"
        )
        interviews_qs = (
            InterviewSchedule.objects.filter(**{int_owner_key: user})
            if int_owner_key
            else InterviewSchedule.objects.none()
        )

        context = {
            "employer": employer,
            "form": form,
            "home_url": home_url,
            "employer_jobs": jobs_qs,
            "active_jobs_count": jobs_qs.count(),
            "applications_count": apps_qs.count(),
            "interviews_count": interviews_qs.count(),
            "recent_applications": apps_qs[:6],
        }
        return render(request, "accounts/employer_dashboard.html", context)

    try:
        student, _ = StudentProfile.objects.get_or_create(
            user=user,
            defaults={"full_name": user.username},
        )
    except IntegrityError:
        student = StudentProfile.objects.filter(user=user).first()

    if request.method == "POST":
        form = StudentProfileForm(request.POST, request.FILES, instance=student)
        if form.is_valid():
            profile = form.save(commit=False)
            photo_file = request.FILES.get("profile_photo")
            if photo_file:
                profile.profile_photo_url = upload_to_cloudinary(
                    photo_file,
                    folder="campus_portal/avatars/students",
                    resource_type="image",
                )
                profile.profile_photo = None

            resume_file = request.FILES.get("resume")
            if resume_file:
                profile.resume_url = upload_to_cloudinary(
                    resume_file,
                    folder="campus_portal/resumes",
                    resource_type="raw",
                )
                profile.resume = None

            profile.save()
            form.save_m2m()
            messages.success(request, "Student profile updated.")
            return redirect("accounts:dashboard")
    else:
        form = StudentProfileForm(instance=student)

    apps_qs = Application.objects.filter(student=user).select_related("job").order_by("-id")
    interviews_qs = InterviewSchedule.objects.filter(application__student=user)

    context = {
        "student": student,
        "form": form,
        "home_url": home_url,
        "applications_count": apps_qs.count(),
        "interviews_count": interviews_qs.count(),
        "recent_applications": apps_qs[:6],
    }
    return render(request, "accounts/student_dashboard.html", context)


@login_required
@never_cache
def logout_view(request):
    logout(request)
    request.session.flush()
    messages.info(request, "Logged out successfully.")
    return redirect("accounts:login")