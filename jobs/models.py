from django.conf import settings
from django.db import models


class JobPost(models.Model):
    JOB_TYPE_CHOICES = (
        ("full_time", "Full Time"),
        ("internship", "Internship"),
        ("part_time", "Part Time"),
    )

    employer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_posts",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    required_skills = models.TextField(
        help_text="Comma-separated skills e.g. Python, Django, SQL"
    )
    location = models.CharField(max_length=120)
    job_type = models.CharField(max_length=20, choices=JOB_TYPE_CHOICES, default="full_time")
    salary_or_stipend = models.CharField(max_length=100, blank=True)
    application_deadline = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.location}"


class Application(models.Model):
    STATUS_CHOICES = (
        ("applied", "Applied"),
        ("shortlisted", "Shortlisted"),
        ("interview_scheduled", "Interview Scheduled"),
        ("rejected", "Rejected"),
        ("selected", "Selected"),
    )

    job = models.ForeignKey(JobPost, on_delete=models.CASCADE, related_name="applications")
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="applications",
    )
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default="applied")
    cover_note = models.TextField(blank=True)
    match_score = models.FloatField(default=0.0)
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("job", "student")
        ordering = ["-applied_at"]

    def __str__(self):
        return f"{self.student.username} -> {self.job.title} ({self.status})"