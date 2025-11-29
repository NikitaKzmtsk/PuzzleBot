from django import forms
from .models import Post, Button, Scenario, ScenarioStep
from botmanager.models import TelegramBot

class PostForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super(PostForm, self).__init__(*args, **kwargs)
        if user:
            self.fields['bot'].queryset = TelegramBot.objects.filter(owner=user)
        self.fields['video'].widget.attrs['accept'] = 'video/mp4,video/*'
    
    class Meta:
        model = Post
        fields = ['bot', 'title', 'content', 'post_type', 'image', 'video', 'document', 'prevent_forwarding']
        widgets = {
            'content': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'post_type': forms.Select(attrs={'class': 'form-control'}),
            'bot': forms.Select(attrs={'class': 'form-control'}),
        }

class ButtonForm(forms.ModelForm):
    class Meta:
        model = Button
        fields = ['button_type', 'text', 'url', 'payment_amount', 'order']
        widgets = {
            'button_type': forms.Select(attrs={'class': 'form-control'}),
            'text': forms.TextInput(attrs={'class': 'form-control'}),
            'url': forms.URLInput(attrs={'class': 'form-control'}),
            'payment_amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
        }

ButtonFormSet = forms.inlineformset_factory(
    Post, Button, form=ButtonForm, extra=1, can_delete=True
)

class ScenarioForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super(ScenarioForm, self).__init__(*args, **kwargs)
        if user:
            self.fields['bot'].queryset = TelegramBot.objects.filter(owner=user)
    
    class Meta:
        model = Scenario
        fields = ['bot', 'name', 'description', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'bot': forms.Select(attrs={'class': 'form-control'}),
        }


class ScenarioStepForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super(ScenarioStepForm, self).__init__(*args, **kwargs)
        if user:
            self.fields['post'].queryset = Post.objects.filter(bot__owner=user)

    class Meta:
        model = ScenarioStep
        fields = ['post', 'order', 'delay_minutes']
        widgets = {
            'post': forms.Select(attrs={'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'delay_minutes': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'step': 1}),
        }


ScenarioStepFormSet = forms.inlineformset_factory(
    Scenario,
    ScenarioStep,
    form=ScenarioStepForm,
    extra=3,
    can_delete=True,
    min_num=1,
    validate_min=True,
)