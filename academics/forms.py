from django import forms
from .models import Announcement, Material, ScheduleEntry

class MaterialForm(forms.ModelForm):
    class Meta:
        model = Material
        fields = ["title", "description", "teaching_assignment", "file"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if uploaded and uploaded.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Fayl hajmi 10 MB dan oshmasligi kerak.")
        return uploaded

class ScheduleEntryForm(forms.ModelForm):
    class Meta:
        model = ScheduleEntry
        fields = "__all__"
        widgets = {"start_time": forms.TimeInput(attrs={"type": "time"}), "end_time": forms.TimeInput(attrs={"type": "time"})}

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_time"), cleaned.get("end_time")
        if start and end and end <= start:
            self.add_error("end_time", "Dars tugash vaqti boshlanish vaqtidan keyin bo‘lishi kerak.")
        return cleaned


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["title", "body", "group"]
        labels = {"title": "E'lon sarlavhasi", "body": "Matn", "group": "Guruh"}
        widgets = {"body": forms.Textarea(attrs={"rows": 5})}
