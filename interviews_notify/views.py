from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from jobs.models import Application
from .forms import InterviewConductForm, InterviewScheduleForm
from .models import InterviewConduct, InterviewSchedule, Notification


def _role(user) -> str:
    return (getattr(user, "role", "") or "").strip().lower()


def _employer_filter_kwargs(user):
    employer_field = next(
        (f for f in Application._meta.get_field("job").related_model._meta.get_fields() if f.name == "employer"),
        None,
    )
    related_model = getattr(employer_field, "related_model", None)
    if related_model and any(f.name == "user" for f in related_model._meta.get_fields()):
        return {"application__job__employer__user": user}
    return {"application__job__employer": user}


def _application_employer_filter_kwargs(user):
    employer_field = next(
        (f for f in Application._meta.get_field("job").related_model._meta.get_fields() if f.name == "employer"),
        None,
    )
    related_model = getattr(employer_field, "related_model", None)
    if related_model and any(f.name == "user" for f in related_model._meta.get_fields()):
        return {"job__employer__user": user}
    return {"job__employer": user}


@login_required
def schedule_interview_view(request, application_id):
    if _role(request.user) != "employer":
        messages.error(request, "Only employers can schedule interviews.")
        return redirect("jobs:applications")

    application = get_object_or_404(
        Application.objects.select_related("job", "student"),
        id=application_id,
        **_application_employer_filter_kwargs(request.user),
    )
    existing_interview = InterviewSchedule.objects.filter(application=application).first()
    is_reschedule = bool(existing_interview)

    if request.method == "POST":
        form = InterviewScheduleForm(request.POST, instance=existing_interview)
        if form.is_valid():
            interview = form.save(commit=False)
            interview.application = application
            interview.save()

            display_dt = (
                timezone.localtime(interview.scheduled_at)
                if timezone.is_aware(interview.scheduled_at)
                else interview.scheduled_at
            )
            action_word = "rescheduled" if is_reschedule else "scheduled"

            Notification.objects.create(
                recipient=application.student,
                sender=request.user,
                application=application,
                message=(
                    f"Interview {action_word} for {application.job.title} "
                    f"on {display_dt.strftime('%d %b %Y, %I:%M %p')} "
                    f"({interview.get_mode_display()})."
                ),
            )
            messages.success(
                request,
                f"Interview {action_word} for {application.student.username}.",
            )
            return redirect("interviews_notify:interviews_list")
    else:
        form = InterviewScheduleForm(instance=existing_interview)

    return render(
        request,
        "interviews_notify/schedule_interview.html",
        {
            "form": form,
            "application": application,
            "is_reschedule": is_reschedule,
        },
    )


@login_required
def conduct_interview_view(request):
    if _role(request.user) != "employer":
        messages.error(request, "Only employers can conduct interviews.")
        return redirect("interviews_notify:interviews_list")

    if request.method == "POST":
        form = InterviewConductForm(request.POST, employer=request.user)
        if form.is_valid():
            conduct = form.save(commit=False)
            conduct.employer = request.user
            conduct.save()

            display_dt = (
                timezone.localtime(conduct.scheduled_at)
                if timezone.is_aware(conduct.scheduled_at)
                else conduct.scheduled_at
            )

            # Notify only students who applied for this specific job/role
            applications = (
                Application.objects.filter(job=conduct.job)
                .select_related("student")
            )
            notifications = [
                Notification(
                    recipient=app.student,
                    sender=request.user,
                    interview=conduct,
                    application=app,
                    message=(
                        f"The employer shared about the interview for {conduct.job.title} "
                        f"({conduct.rounds}, {conduct.get_mode_display()} on "
                        f"{display_dt.strftime('%d %b %Y, %I:%M %p')})."
                    ),
                )
                for app in applications
            ]
            if notifications:
                Notification.objects.bulk_create(notifications)

            messages.success(
                request,
                f"Interview published for {conduct.job.title}. Notified {len(notifications)} applicant(s).",
            )
            return redirect("interviews_notify:interviews_list")
    else:
        form = InterviewConductForm(employer=request.user)

    return render(
        request,
        "interviews_notify/conduct_interview.html",
        {"form": form},
    )


@login_required
def delete_interview_conduct_view(request, interview_id):
    if _role(request.user) != "employer":
        messages.error(request, "Only employers can delete conducted interviews.")
        return redirect("interviews_notify:interviews_list")

    conduct = get_object_or_404(
        InterviewConduct,
        id=interview_id,
        employer=request.user,
    )
    if request.method == "POST":
        job_title = conduct.job.title
        conduct.delete()
        messages.success(request, f"Interview for {job_title} deleted.")
    return redirect("interviews_notify:interviews_list")


@login_required
def interviews_list_view(request):
    if _role(request.user) == "employer":
        interviews = (
            InterviewSchedule.objects.filter(**_employer_filter_kwargs(request.user))
            .select_related("application__job", "application__student")
            .order_by("scheduled_at")
        )
        conducted_interviews = (
            InterviewConduct.objects.filter(employer=request.user)
            .select_related("job")
            .order_by("-created_at")
        )
    else:
        interviews = (
            InterviewSchedule.objects.filter(application__student=request.user)
            .select_related("application__job", "application__job__employer")
            .order_by("scheduled_at")
        )
        applied_job_ids = Application.objects.filter(student=request.user).values_list("job_id", flat=True)
        conducted_interviews = (
            InterviewConduct.objects.filter(job_id__in=applied_job_ids)
            .select_related("job", "employer")
            .order_by("-created_at")
        )

    return render(
        request,
        "interviews_notify/interviews_list.html",
        {
            "interviews": interviews,
            "conducted_interviews": conducted_interviews,
        },
    )


@login_required
def notifications_view(request):
    user_notifications = Notification.objects.filter(recipient=request.user).select_related(
        "sender", "interview", "interview__job"
    )

    if request.method == "POST" and request.POST.get("mark_all_read"):
        user_notifications.filter(is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect("interviews_notify:notifications")

    return render(
        request,
        "interviews_notify/notifications.html",
        {"notifications": user_notifications},
    )


@login_required
def reply_notification_view(request, notification_id):
    note = get_object_or_404(Notification, id=notification_id, recipient=request.user)
    if request.method != "POST":
        return redirect("interviews_notify:notifications")

    reply_text = (request.POST.get("reply_text") or "").strip()
    if not reply_text:
        messages.error(request, "Reply message cannot be empty.")
        return redirect("interviews_notify:notifications")

    if len(reply_text) > 300:
        messages.error(request, "Reply must be 300 characters or fewer.")
        return redirect("interviews_notify:notifications")

    role = _role(request.user)

    # Student -> Employer (once only)
    if role != "employer":
        if note.has_student_replied:
            messages.error(request, "You have already replied to this notification (once only).")
            return redirect("interviews_notify:notifications")

        target_employer = note.sender or (note.interview.employer if note.interview else None)
        if not target_employer:
            messages.error(request, "Unable to find the employer to reply to.")
            return redirect("interviews_notify:notifications")

        note.student_reply = reply_text
        note.student_replied_at = timezone.now()
        note.is_read = True
        note.save(update_fields=["student_reply", "student_replied_at", "is_read"])

        job_title = note.interview.job.title if note.interview else (
            note.application.job.title if note.application else "Interview"
        )
        Notification.objects.create(
            recipient=target_employer,
            sender=request.user,
            interview=note.interview,
            application=note.application,
            student_reply=reply_text,
            student_replied_at=note.student_replied_at,
            message=f"Replied ({request.user.username} - {job_title}): {reply_text}",
        )
        messages.success(request, "Reply sent to the employer.")
        return redirect("interviews_notify:notifications")

    # Employer -> Student (once only)
    if note.has_employer_replied:
        messages.error(request, "You have already replied to this message (once only).")
        return redirect("interviews_notify:notifications")

    if not note.sender:
        messages.error(request, "Unable to find the student to reply to.")
        return redirect("interviews_notify:notifications")

    note.employer_reply = reply_text
    note.employer_replied_at = timezone.now()
    note.is_read = True
    note.save(update_fields=["employer_reply", "employer_replied_at", "is_read"])

    job_title = note.interview.job.title if note.interview else (
        note.application.job.title if note.application else "Interview"
    )
    Notification.objects.create(
        recipient=note.sender,
        sender=request.user,
        interview=note.interview,
        application=note.application,
        employer_reply=reply_text,
        employer_replied_at=note.employer_replied_at,
        message=f"Employer replied ({job_title}): {reply_text}",
    )
    messages.success(request, f"Reply sent to {note.sender.username}.")
    return redirect("interviews_notify:notifications")