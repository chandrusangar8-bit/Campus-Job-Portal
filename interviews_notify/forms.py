from django import forms
from django.utils import timezone
from jobs.models import JobPost
from .models import InterviewConduct, InterviewSchedule


class InterviewScheduleForm(forms.ModelForm):
    class Meta:
        model = InterviewSchedule
        fields = ["scheduled_at", "mode", "meeting_link_or_location", "notes"]
        widgets = {
            "scheduled_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]

        if self.instance and self.instance.pk and self.instance.scheduled_at:
            dt = self.instance.scheduled_at
            if timezone.is_aware(dt):
                dt = timezone.localtime(dt)
            self.initial["scheduled_at"] = dt.strftime("%Y-%m-%dT%H:%M")

    def clean_scheduled_at(self):
        scheduled_at = self.cleaned_data.get("scheduled_at")
        if scheduled_at and not (self.instance and self.instance.pk):
            now = timezone.localtime(timezone.now()) if timezone.is_aware(scheduled_at) else timezone.now()
            if scheduled_at < now:
                raise forms.ValidationError("Interview date/time cannot be in the past.")
        return scheduled_at

    def clean(self):
        cleaned_data = super().clean()
        mode = cleaned_data.get("mode")
        location = (cleaned_data.get("meeting_link_or_location") or "").strip()

        if mode == InterviewSchedule.ModeChoices.ONLINE and not location:
            self.add_error(
                "meeting_link_or_location",
                "Please provide a meeting link for online interviews.",
            )
        return cleaned_data


class InterviewConductForm(forms.ModelForm):
    class Meta:
        model = InterviewConduct
        fields = [
            "job",
            "rounds",
            "mode",
            "scheduled_at",
            "meeting_link_or_location",
            "notes",
        ]
        widgets = {
            "rounds": forms.TextInput(
                attrs={"placeholder": "e.g., Round 1: Aptitude, Round 2: Technical, HR"}
            ),
            "scheduled_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "meeting_link_or_location": forms.TextInput(
                attrs={"placeholder": "Google Meet link or Campus Hall / Venue"}
            ),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, employer=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]

        if employer is not None:
            # Dynamically support JobPost.employer pointing to User or an Employer profile
            employer_field = next(
                (f for f in JobPost._meta.get_fields() if f.name == "employer"),
                None,
            )
            related_model = getattr(employer_field, "related_model", None)
            if related_model and any(f.name == "user" for f in related_model._meta.get_fields()):
                self.fields["job"].queryset = JobPost.objects.filter(employer__user=employer)
            else:
                self.fields["job"].queryset = JobPost.objects.filter(employer=employer)

    def clean_scheduled_at(self):
        scheduled_at = self.cleaned_data.get("scheduled_at")
        if scheduled_at:
            now = timezone.localtime(timezone.now()) if timezone.is_aware(scheduled_at) else timezone.now()
            if scheduled_at < now:
                raise forms.ValidationError("Interview date/time cannot be in the past.")
        return scheduled_at

    def clean(self):
        cleaned_data = super().clean()
        mode = cleaned_data.get("mode")
        location = (cleaned_data.get("meeting_link_or_location") or "").strip()

        if mode == InterviewConduct.ModeChoices.ONLINE and not location:
            self.add_error(
                "meeting_link_or_location",
                "Please provide a meeting link for online interviews.",
            )
        return cleaned_data