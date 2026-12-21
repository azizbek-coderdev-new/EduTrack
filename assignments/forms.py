from django import forms
from .models import Assignment, Submission

class AssignmentForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ["teaching_assignment", "title", "description", "due_at", "max_score", "attachment", "is_published"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "due_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }
        labels = {"teaching_assignment": "Guruh va fan", "due_at": "Topshirish muddati", "max_score": "Maksimal ball", "is_published": "Darhol e’lon qilish"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["due_at"].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean_attachment(self):
        uploaded = self.cleaned_data.get("attachment")
        if uploaded and uploaded.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Fayl hajmi 10 MB dan oshmasligi kerak.")
        return uploaded

class SubmissionForm(forms.ModelForm):
    class Meta:
        model = Submission
        fields = ["answer_text", "attachment"]
        widgets = {"answer_text": forms.Textarea(attrs={"rows": 6, "placeholder": "Javobingizni shu yerga yozing..."})}
        labels = {"answer_text": "Javob matni", "attachment": "Fayl biriktirish"}

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("answer_text") and not cleaned.get("attachment"):
            raise forms.ValidationError("Javob matni yoki fayl biriktirishingiz kerak.")
        return cleaned

    def clean_attachment(self):
        uploaded = self.cleaned_data.get("attachment")
        if uploaded and uploaded.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Fayl hajmi 10 MB dan oshmasligi kerak.")
        return uploaded

class GradeForm(forms.ModelForm):
    class Meta:
        model = Submission
        fields = ["score", "feedback"]
        widgets = {"feedback": forms.Textarea(attrs={"rows": 4, "placeholder": "O‘quvchiga izoh..."})}
        labels = {"score": "Berilgan ball", "feedback": "O‘qituvchi izohi"}

    def __init__(self, *args, max_score=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_score = max_score
        self.fields["score"].required = True

    def clean_score(self):
        score = self.cleaned_data.get("score")
        if score is not None and self.max_score is not None and score > self.max_score:
            raise forms.ValidationError(f"Ball {self.max_score} dan oshmasligi kerak.")
        if score is not None and score < 0:
            raise forms.ValidationError("Ball manfiy bo‘lishi mumkin emas.")
        return score
