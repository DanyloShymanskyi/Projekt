from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Review

User = get_user_model()


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'text']
        widgets = {'rating': forms.Select(choices=[(n, n) for n in range(1, 11)])}


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        label='Adres e-mail',
        required=False,
        help_text='Opcjonalny – potrzebny do otrzymywania przypomnień o seansach.',
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get('email', '').strip()
        if commit:
            user.save()
        return user


class ProfileEmailForm(forms.ModelForm):
    email = forms.EmailField(
        label='Adres e-mail do przypomnień',
        required=False,
        help_text='Na ten adres wyślemy przypomnienie o nadchodzących seansach, na które się zapiszesz.',
    )

    class Meta:
        model = User
        fields = ['email']

    def clean_email(self):
        return (self.cleaned_data.get('email') or '').strip()
