from django import forms

from .models import Question, Reply


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ("title", "body")
        labels = {"body": "Your question"}
        widgets = {"body": forms.Textarea(attrs={"rows": 6})}


class ReplyForm(forms.ModelForm):
    class Meta:
        model = Reply
        fields = ("body",)
        labels = {"body": "Your reply"}
        widgets = {"body": forms.Textarea(attrs={"rows": 5})}
