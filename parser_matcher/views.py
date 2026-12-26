from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from accounts.models import StudentProfile
from jobs.models import Application, JobPost
from .utils import calculate_job_match, extract_student_skills


def _normalize_role(user) -> str:
    return (getattr(user, "role", "") or "").strip().lower()


@login_required
def recommended_jobs_view(request):
    if _normalize_role(request.user) != "student":
        messages.error(request, "Skill-based recommendations are for students.")
        return redirect("jobs:job_list")

    student_profile, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"full_name": request.user.username},
    )

    student_skills = extract_student_skills(student_profile)
    applied_job_ids = set(
        Application.objects.filter(student=request.user).values_list("job_id", flat=True)
    )

    jobs = JobPost.objects.filter(is_active=True).order_by("-created_at")
    recommendations = []

    for job in jobs:
        job_skills_raw = (
            getattr(job, "required_skills", "")
            or getattr(job, "skills", "")
            or getattr(job, "skills_required", "")
            or ""
        )
        match_data = calculate_job_match(student_skills, job_skills_raw)
        recommendations.append(
            {
                "job": job,
                "score": match_data["score"],
                "matched": match_data["matched"],
                "missing": match_data["missing"],
                "match_percentage": match_data["score"],
                "matched_skills": match_data["matched"],
                "missing_skills": match_data["missing"],
                "is_applied": job.id in applied_job_ids,
            }
        )

    recommendations.sort(key=lambda item: item["score"], reverse=True)

    return render(
        request,
        "parser_matcher/recommendations.html",
        {
            "student_skills": sorted(student_skills),
            "recommendations": recommendations,
            "has_resume": bool(student_profile.resume),
        },
    )