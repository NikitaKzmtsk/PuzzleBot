from django import forms

from .models import TelegramBot, CRMIntegration


class TelegramBotForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        self.owner = kwargs.pop('owner', None)
        super().__init__(*args, **kwargs)

    class Meta:
        model = TelegramBot
        fields = ['name', 'token']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Puzzlebot Pro'}),
            'token': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11'}),
        }

    def save(self, commit=True):
        bot = super().save(commit=False)
        if self.owner is not None:
            bot.owner = self.owner
        if commit:
            bot.save()
        return bot


class CRMIntegrationForm(forms.ModelForm):
    class Meta:
        model = CRMIntegration
        fields = ['name', 'webhook_url', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'webhook_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://your.bitrix24.ru/rest/.../crm.lead.add.json'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

