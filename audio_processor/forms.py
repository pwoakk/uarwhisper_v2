from django import forms
from .models import Audio


class AudioForm(forms.ModelForm):
    class Meta:
        model = Audio
        fields = ['audio_file']
        labels = {
            'audio_file': 'Выберите аудиофайл',
        }


from .models import AudioFragment

class FragmentForm(forms.ModelForm):
    class Meta:
        model = AudioFragment
        fields = ['fragment_text']
        labels = {
            'fragment_text': 'Текст фрагмента',
        }
