from django import forms
from .models import Application, JobPost

ALLOWED_RESUME_EXTENSIONS = (".pdf", ".doc", ".docx")


class JobPostForm(forms.ModelForm):
    class Meta:
        model = JobPost
        fields = [
            "title",
            "location",
            "job_type",
            "salary_or_stipend",
            "required_skills",
            "description",
            "is_active",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name != "is_active":
                field.required = True
                field.widget.attrs["required"] = "required"

    def clean_title(self):
        return (self.cleaned_data.get("title") or "").strip()

    def clean_location(self):
        return (self.cleaned_data.get("location") or "").strip()

    def clean_salary_or_stipend(self):
        return (self.cleaned_data.get("salary_or_stipend") or "").strip()

    def clean_required_skills(self):
        return (self.cleaned_data.get("required_skills") or "").strip()

    def clean_description(self):
        return (self.cleaned_data.get("description") or "").strip()


class GoogleApplicationForm(forms.ModelForm):
    GENDER_CHOICES = [
        ("", "Select gender"),
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
        ("Prefer not to say", "Prefer not to say"),
    ]

    gmail = forms.EmailField(
        label="Gmail",
        required=True,
        widget=forms.EmailInput(
            attrs={"placeholder": "name@gmail.com", "required": "required"}
        ),
    )
    full_name = forms.CharField(
        label="Full Name",
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={"required": "required"}),
    )
    dob = forms.DateField(
        label="Date of Birth",
        required=True,
        widget=forms.DateInput(attrs={"type": "date", "required": "required"}),
    )
    gender = forms.ChoiceField(
        label="Gender",
        choices=GENDER_CHOICES,
        required=True,
        widget=forms.Select(attrs={"required": "required"}),
    )
    college_name = forms.CharField(
        label="College Name",
        max_length=200,
        required=True,
        widget=forms.TextInput(attrs={"required": "required"}),
    )
    degree = forms.CharField(
        label="Degree",
        max_length=120,
        required=True,
        widget=forms.TextInput(
            attrs={"placeholder": "e.g. B.Tech IT", "required": "required"}
        ),
    )
    mobile_no = forms.CharField(
        label="Mobile No",
        max_length=20,
        required=True,
        widget=forms.TextInput(
            attrs={"placeholder": "+91 XXXXX XXXXX", "required": "required"}
        ),
    )
    skills = forms.CharField(
        label="Your Skills",
        required=True,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Python, Django, MySQL, React",
                "required": "required",
            }
        ),
    )
    resume = forms.FileField(
        label="Resume",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.doc,.docx"}),
    )

    class Meta:
        model = Application
        fields = []

    def __init__(self, *args, **kwargs):
        self.student_profile = kwargs.pop("student_profile", None)
        super().__init__(*args, **kwargs)
        has_saved_resume = bool(
            (self.instance and self.instance.pk and getattr(self.instance, "resume", None))
            or (self.student_profile and getattr(self.student_profile, "resume", None))
        )
        if not has_saved_resume and "resume" in self.fields:
            self.fields["resume"].widget.attrs["required"] = "required"

    def clean_gmail(self):
        return (self.cleaned_data.get("gmail") or "").strip().lower()

    def clean_full_name(self):
        return (self.cleaned_data.get("full_name") or "").strip()

    def clean_college_name(self):
        return (self.cleaned_data.get("college_name") or "").strip()

    def clean_degree(self):
        return (self.cleaned_data.get("degree") or "").strip()

    def clean_mobile_no(self):
        return (self.cleaned_data.get("mobile_no") or "").strip()

    def clean_skills(self):
        return (self.cleaned_data.get("skills") or "").strip()

    def clean_resume(self):
        uploaded = self.cleaned_data.get("resume")
        if uploaded:
            name = (getattr(uploaded, "name", "") or "").lower()
            if not name.endswith(ALLOWED_RESUME_EXTENSIONS):
                raise forms.ValidationError(
                    "Only PDF, DOC, or DOCX resume files are allowed."
                )
            return uploaded

        if self.instance and self.instance.pk and getattr(self.instance, "resume", None):
            return self.instance.resume

        if self.student_profile and getattr(self.student_profile, "resume", None):
            return self.student_profile.resume

        raise forms.ValidationError("Please upload your resume (PDF, DOC, or DOCX).")