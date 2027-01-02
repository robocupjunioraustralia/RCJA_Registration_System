from django import forms

from .models import Question, QuestionResponse

import datetime

class QuestionResponseForm(forms.ModelForm):
    class Meta:
        model = QuestionResponse
        fields = ['question', 'response']

    # Override init to set user and question
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Question field - disabled because set through existing or initial value in the view
        self.fields['question'].disabled = True
        self.fields['question'].widget = forms.HiddenInput()

        # Response
        question_id = self.initial.get('question')
        if question_id is not None:
            question = Question.objects.get(pk=question_id)
            self.fields['response'].label = f"{'Required: ' if question.required else ''}{question.questionText}"
            self.fields['response'].required = question.required
    
    def has_changed(self, *args, **kwargs):
        if not self.instance.pk:
            return True
        return super().has_changed(*args, **kwargs)
