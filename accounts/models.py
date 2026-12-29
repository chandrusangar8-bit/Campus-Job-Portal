from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = (
        ("student", "Student"),
        ("employer", "Employer"),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student")
    email = models.EmailField(unique=True)

    def __str__(self):
        return f"{self.username} ({self.role})"


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student_profile")
    profile_photo = models.ImageField(upload_to="avatars/students/", null=True, blank=True)
    profile_photo_url = models.URLField(max_length=500, blank=True, default="")
    full_name = models.CharField(max_length=150)
    department = models.CharField(max_length=100, blank=True)
    graduation_year = models.PositiveIntegerField(null=True, blank=True)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    skills = models.TextField(blank=True, help_text="Comma-separated skills e.g. Python, Django, SQL")
    resume = models.FileField(upload_to="resumes/", null=True, blank=True)
    resume_url = models.URLField(max_length=500, blank=True, default="")

    def __str__(self):
        return self.full_name or self.user.username


class EmployerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="employer_profile")
    profile_photo = models.ImageField(upload_to="avatars/employers/", null=True, blank=True)
    profile_photo_url = models.URLField(max_length=500, blank=True, default="")
    company_name = models.CharField(max_length=200)
    industry = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=150, blank=True)
    website = models.URLField(blank=True)

    def __str__(self):
        return self.company_name