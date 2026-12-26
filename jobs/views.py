import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import EmployerProfile, StudentProfile
from search_engine import services as search_services
from search_engine.services import index_job_post, search_jobs
from .forms import GoogleApplicationForm, JobPostForm
from .models import Application, JobPost

EMPLOYER_ROLES = {"employer", "recruiter", "company"}


def _normalize_role(user):
    return (getattr(user, "role", "") or "").strip().lower()


def _tokenize_skills(raw_text):
    if not raw_text:
        return set()
    cleaned = re.sub(r"[,;/|\n\r]+", " ", str(raw_text).lower())
    tokens = [re.sub(r"[^\w\+\#\.\-]", "", tok).strip() for tok in cleaned.split()]
    return {tok for tok in tokens if tok}


def calculate_skill_match(student_skills_text, job_skills_text):
    student_tokens = _tokenize_skills(student_skills_text)
    job_tokens = _tokenize_skills(job_skills_text)

    if not job_tokens:
        return {"score": 0, "matched": [], "missing": []}

    matched = sorted(student_tokens & job_tokens)
    missing = sorted(job_tokens - student_tokens)
    score = round((len(matched) / len(job_tokens)) * 100)
    return {"score": score, "matched": matched, "missing": missing}


def _is_job_owner(user, job):
    if _normalize_role(user) not in EMPLOYER_ROLES:
        return False

    employer_obj = getattr(job, "employer", None)
    if employer_obj is None:
        return False

    if employer_obj == user:
        return True
    if getattr(employer_obj, "user_id", None) == user.id:
        return True
    return False


@login_required
def job_list_view(request):
    query = request.GET.get("q", "").strip()
    location = request.GET.get("location", "").strip()
    job_type = request.GET.get("job_type", "").strip()
    skill = request.GET.get("skill", "").strip()

    has_filters = any([query, location, job_type, skill])
    if has_filters:
        jobs = search_jobs(
            query=query,
            location=location,
            job_type=job_type,
            skill=skill,
        )
    else:
        jobs = JobPost.objects.filter(is_active=True).order_by("-created_at")

    applied_job_ids = set()
    if _normalize_role(request.user) == "student":
        applied_job_ids = set(
            Application.objects.filter(student=request.user).values_list("job_id", flat=True)
        )

    return render(
        request,
        "jobs/job_list.html",
        {
            "jobs": jobs,
            "applied_job_ids": applied_job_ids,
            "query": query,
            "location": location,
            "job_type": job_type,
            "skill": skill,
        },
    )


@login_required
def job_create_view(request):
    if _normalize_role(request.user) not in EMPLOYER_ROLES:
        messages.error(request, "Only employers can post jobs.")
        return redirect("jobs:job_list")

    EmployerProfile.objects.get_or_create(
        user=request.user,
        defaults={"company_name": f"{request.user.username} Company"},
    )

    if request.method == "POST":
        form = JobPostForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.employer = request.user
            job.save()
            index_job_post(job)
            messages.success(request, f"Job '{job.title}' posted successfully.")
            return redirect("jobs:job_list")
    else:
        form = JobPostForm()

    return render(request, "jobs/job_form.html", {"form": form})


@login_required
@require_POST
def job_delete_view(request, job_id):
    job = get_object_or_404(JobPost, id=job_id)

    if not _is_job_owner(request.user, job):
        raise PermissionDenied("You can only delete jobs created by your account.")

    title = job.title
    job_pk = job.pk
    job.delete()

    for fn_name in ("delete_job_post", "remove_job_post", "deindex_job_post"):
        fn = getattr(search_services, fn_name, None)
        if callable(fn):
            try:
                fn(job_pk)
            except TypeError:
                try:
                    fn(title)
                except Exception:
                    pass
            except Exception:
                pass
            break

    messages.success(request, f"Job '{title}' deleted successfully.")
    return redirect("jobs:job_list")


@login_required
def job_apply_view(request, job_id):
    if _normalize_role(request.user) != "student":
        messages.error(request, "Only students can apply to jobs.")
        return redirect("jobs:job_list")

    job = get_object_or_404(JobPost, id=job_id, is_active=True)
    student_profile, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"full_name": request.user.username},
    )

    if Application.objects.filter(job=job, student=request.user).exists():
        messages.info(request, "You have already applied for this job.")
        return redirect("jobs:job_list")

    initial_data = {
        "gmail": request.user.email,
        "full_name": student_profile.full_name or request.user.username,
        "degree": getattr(student_profile, "department", "") or "",
        "skills": getattr(student_profile, "skills", "") or "",
    }
    if hasattr(student_profile, "mobile_no"):
        initial_data["mobile_no"] = getattr(student_profile, "mobile_no", "") or ""

    if request.method == "POST":
        form = GoogleApplicationForm(
            request.POST,
            request.FILES,
            student_profile=student_profile,
        )
        if form.is_valid():
            app_obj = form.save(commit=False)
            app_obj.job = job
            app_obj.student = request.user

            uploaded_resume = form.cleaned_data.get("resume") or student_profile.resume
            if uploaded_resume and hasattr(app_obj, "resume_snapshot"):
                app_obj.resume_snapshot = uploaded_resume

            if form.cleaned_data.get("resume"):
                student_profile.resume = form.cleaned_data["resume"]

            student_profile.full_name = form.cleaned_data["full_name"]
            student_profile.department = form.cleaned_data["degree"]
            student_profile.skills = form.cleaned_data["skills"]
            if hasattr(student_profile, "mobile_no"):
                student_profile.mobile_no = form.cleaned_data["mobile_no"]

            student_profile.save()
            app_obj.save()
            messages.success(request, f"Applied to '{job.title}' successfully.")
            return redirect("jobs:job_list")
    else:
        form = GoogleApplicationForm(initial=initial_data, student_profile=student_profile)

    return render(
        request,
        "jobs/job_apply.html",
        {"form": form, "job": job, "student_profile": student_profile},
    )


@login_required
def my_applications_view(request):
    if _normalize_role(request.user) in EMPLOYER_ROLES:
        employer_field = JobPost._meta.get_field("employer")
        related_model = employer_field.related_model
        related_field_names = {f.name for f in related_model._meta.get_fields()}

        if "user" in related_field_names:
            employer_filter = {"job__employer__user": request.user}
        else:
            employer_filter = {"job__employer": request.user}

        applications = (
            Application.objects.filter(**employer_filter)
            .select_related("job", "student", "job__employer")
            .order_by("-applied_at")
        )
    else:
        applications = (
            Application.objects.filter(student=request.user)
            .select_related("job", "job__employer")
            .order_by("-applied_at")
        )

    return render(
        request,
        "jobs/applications_list.html",
        {"applications": applications},
    )