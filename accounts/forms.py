from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import EmployerProfile, StudentProfile, User

EMPLOYER_ROLE_ALIASES = {"employer", "employee", "recruiter", "company"}


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(max_length=150, required=False)
    role = forms.ChoiceField(choices=User.ROLE_CHOICES, initial="student")
    company_name = forms.CharField(
        max_length=150,
        required=False,
        label="Company Name",
    )

    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "full_name",
            "role",
            "company_name",
            "password1",
            "password2",
        )

    def clean_role(self):
        raw = (self.cleaned_data.get("role") or "").strip().lower()
        if raw in EMPLOYER_ROLE_ALIASES:
            return "employer"
        return "student"

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip().lower()

    def clean(self):
        cleaned_data = super().clean()
        raw_role = (
            self.data.get("role")
            or cleaned_data.get("role")
            or ""
        ).strip().lower()
        role = "employer" if raw_role in EMPLOYER_ROLE_ALIASES else "student"
        cleaned_data["role"] = role

        company_name = (cleaned_data.get("company_name") or "").strip()
        full_name = (cleaned_data.get("full_name") or "").strip()
        username = (cleaned_data.get("username") or "").strip()

        if role == "employer":
            if not company_name:
                self.add_error("company_name", "This field is required.")
            if not full_name:
                cleaned_data["full_name"] = company_name or username or "Employer"
        else:
            if not full_name:
                cleaned_data["full_name"] = username or "Student"

        cleaned_data["company_name"] = company_name
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get("email", "")
        user.role = self.cleaned_data.get("role", "student")
        if commit:
            user.save()
            self.save_m2m()
        return user


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = [
            "profile_photo",
            "full_name",
            "department",
            "graduation_year",
            "cgpa",
            "skills",
            "resume",
        ]
        widgets = {
            "profile_photo": forms.ClearableFileInput(attrs={"accept": "image/*"}),
            "skills": forms.Textarea(attrs={"rows": 3, "placeholder": "Python, Django, SQL"}),
            "resume": forms.ClearableFileInput(attrs={"accept": ".pdf,.doc,.docx"}),
        }


class EmployerProfileForm(forms.ModelForm):
    class Meta:
        model = EmployerProfile
        fields = [
            "profile_photo",
            "company_name",
            "industry",
            "location",
            "website",
        ]
        widgets = {
            "profile_photo": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }