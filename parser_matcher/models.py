from django.conf import settings
from django.db import models


class ParsedResume(models.Model):
    student = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="parsed_resume",
    )
    extracted_text = models.TextField(blank=True)
    detected_skills = models.TextField(
        blank=True,
        help_text="Normalized comma-separated skills extracted from resume",
    )
    parsed_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Parsed Resume - {self.student.username}"