from django.conf import settings
from django.db import models
from jobs.models import Application, JobPost


class InterviewSchedule(models.Model):
    class ModeChoices(models.TextChoices):
        ONLINE = "online", "Online"
        IN_PERSON = "in_person", "In Person"

    application = models.OneToOneField(
        Application,
        on_delete=models.CASCADE,
        related_name="interview",
    )
    scheduled_at = models.DateTimeField()
    mode = models.CharField(
        max_length=20,
        choices=ModeChoices.choices,
        default=ModeChoices.ONLINE,
    )
    meeting_link_or_location = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_at"]

    def __str__(self):
        return f"Interview: {self.application.student.username} - {self.application.job.title}"


class InterviewConduct(models.Model):
    class ModeChoices(models.TextChoices):
        ONLINE = "online", "Online"
        IN_PERSON = "in_person", "In Person"
        PHONE = "phone", "Phone"

    job = models.ForeignKey(
        JobPost,
        on_delete=models.CASCADE,
        related_name="conducted_interviews",
    )
    employer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_interviews",
    )
    rounds = models.CharField(max_length=120)
    mode = models.CharField(
        max_length=20,
        choices=ModeChoices.choices,
        default=ModeChoices.ONLINE,
    )
    scheduled_at = models.DateTimeField()
    meeting_link_or_location = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.job.title} - {self.rounds}"


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
    )
    interview = models.ForeignKey(
        InterviewConduct,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)

    # Single reply: Student -> Employer
    student_reply = models.CharField(max_length=300, blank=True)
    student_replied_at = models.DateTimeField(null=True, blank=True)

    # Single reply: Employer -> Student
    employer_reply = models.CharField(max_length=300, blank=True)
    employer_replied_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def has_student_replied(self):
        return bool((self.student_reply or "").strip())

    @property
    def has_employer_replied(self):
        return bool((self.employer_reply or "").strip())

    def __str__(self):
        return f"{self.recipient.username}: {self.message[:40]}"