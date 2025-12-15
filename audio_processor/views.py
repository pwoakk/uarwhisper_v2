import os
from tempfile import NamedTemporaryFile

from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView, ListView

from .forms import AudioForm, FragmentForm
from .models import Audio, AudioFragment, AudioLog
from .utils import split_audio_by_silence, transcribe


from django.contrib.auth import get_user_model

User = get_user_model()


@method_decorator(login_required, name='dispatch')
class AudioLogListView(ListView):
    model = AudioLog
    template_name = 'audio_logs.html'
    context_object_name = 'logs'
    paginate_by = 50

    def get_queryset(self):
        qs = super().get_queryset().select_related('user', 'audio', 'fragment')
        user = self.request.user

        # фильтр по конкретному аудио — либо в URL, либо в GET
        audio_id = self.kwargs.get('audio_id') or self.request.GET.get('audio')
        user_id = self.request.GET.get('user')

        # обычный пользователь — только свои логи
        if not user.is_staff:
            qs = qs.filter(user=user)
        else:
            # staff может фильтровать по user
            if user_id:
                qs = qs.filter(user_id=user_id)

        if audio_id:
            qs = qs.filter(audio_id=audio_id)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # список пользователей для фильтра, только для staff
        if self.request.user.is_staff:
            ctx['users'] = User.objects.order_by('username')
        # чтобы удобно подсвечивать текущие фильтры
        ctx['filter_user_id'] = self.request.GET.get('user') or ''
        ctx['filter_audio_id'] = self.kwargs.get('audio_id') or self.request.GET.get('audio') or ''
        return ctx


# ============================
#   Г Л А В Н А Я
# ============================
class MainView(TemplateView):
    template_name = 'main.html'


# ============================
#   С П И С О К  А У Д И О
# ============================
@method_decorator(login_required, name='dispatch')
class AudioListView(ListView):
    model = Audio
    template_name = 'audio_list.html'
    context_object_name = 'audio_list'

    def get_queryset(self):
        qs = super().get_queryset()
        # показываем только свои записи
        return qs.filter(user=self.request.user)


# ============================
#   З А Г Р У З К А  А У Д И О
# ============================
@login_required
def upload_audio(request):
    if request.method == 'POST':
        form = AudioForm(request.POST, request.FILES)
        if form.is_valid():
            # 1) сохраняем исходное аудио
            audio: Audio = form.save(commit=False)
            audio.user = request.user
            audio.save()

            AudioLog.objects.create(
                user=request.user,
                audio=audio,
                action='upload',
                info={'file': audio.audio_file.name},
            )

            audio_path = audio.audio_file.path

            # 2) режем на фрагменты по тишине
            fragments = split_audio_by_silence(audio_path)
            base_name = os.path.splitext(os.path.basename(audio.audio_file.name))[0]

            AudioLog.objects.create(
                user=request.user,
                audio=audio,
                action='split',
                info={'fragments_count': len(fragments)},
            )

            # 3) сохраняем каждый фрагмент + расшифровка
            for idx, fragment in enumerate(fragments, start=1):
                frag_obj = AudioFragment(
                    audio=audio,
                    fragment_index=idx,
                )

                # временный файл для pydub -> FileField
                with NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
                    tmp_name = tmp.name
                    fragment.export(tmp_name, format='wav')
                    tmp.seek(0)
                    frag_obj.fragment_file.save(
                        f'{base_name}_fragment_{idx}.wav',
                        tmp,
                    )

                # подчистим временный файл
                if os.path.exists(tmp_name):
                    os.remove(tmp_name)

                # расшифровка
                text = transcribe(frag_obj.fragment_file.path)
                frag_obj.fragment_text = text
                frag_obj.save()

                AudioLog.objects.create(
                    user=request.user,
                    audio=audio,
                    fragment=frag_obj,
                    action='transcribe',
                    info={'fragment_index': idx},
                )

            # 4) собираем полный текст
            full_text = " ".join(
                audio.fragments.order_by('fragment_index').values_list('fragment_text', flat=True)
            ).strip()
            audio.text = full_text
            audio.save(update_fields=['text'])

            return redirect('audio_detail', audio_id=audio.id)
    else:
        form = AudioForm()

    return render(request, 'upload_audio.html', {'form': form})


# ============================
#   С Т Р А Н И Ц А  А У Д И О
# ============================
@login_required
def audio_detail(request, audio_id: int):
    audio = get_object_or_404(Audio, pk=audio_id)

    # доступ только владельцу или staff
    if audio.user and audio.user != request.user and not request.user.is_staff:
        raise Http404()

    # если прилетел POST с audio_text (пока на будущее)
    if request.method == 'POST' and 'audio_text' in request.POST:
        audio.text = request.POST['audio_text']
        audio.save(update_fields=['text'])

        AudioLog.objects.create(
            user=request.user,
            audio=audio,
            action='edit_fragment',   # при желании можно завести отдельный action 'edit_audio_text'
            info={'source': 'audio_detail'},
        )

        return redirect('audio_detail', audio_id=audio.id)

    fragments = audio.fragments.all()

    return render(
        request,
        'audio_detail.html',
        {
            'audio': audio,
            'audio_fragments': fragments,  # имя под твой шаблон
        },
    )


# ============================
#   Р Е Д А К Т И Р О В А Н И Е  Ф Р А Г М Е Н Т А  (AJAX)
# ============================
@login_required
@require_POST
def edit_fragment(request, fragment_id: int):
    fragment = get_object_or_404(AudioFragment, pk=fragment_id)
    audio = fragment.audio

    # только владелец или staff
    if audio.user and audio.user != request.user and not request.user.is_staff:
        return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)

    form = FragmentForm(request.POST, instance=fragment)
    if form.is_valid():
        fragment = form.save()

        # пересобираем общий текст
        full_text = " ".join(
            audio.fragments.order_by('fragment_index').values_list('fragment_text', flat=True)
        ).strip()
        audio.text = full_text
        audio.save(update_fields=['text'])

        AudioLog.objects.create(
            user=request.user,
            audio=audio,
            fragment=fragment,
            action='edit_fragment',
            info={'fragment_index': fragment.fragment_index},
        )

        return JsonResponse({
            'success': True,
            'fragment_id': fragment.id,
            'fragment_text': fragment.fragment_text,
            'audio_text': audio.text,
        })

    # если невалидно — отдадим ошибки
    return JsonResponse({'success': False, 'errors': form.errors}, status=400)


# ============================
#   У Д А Л Е Н И Е  Ф Р А Г М Е Н Т А  (AJAX)
# ============================
@login_required
@require_POST
def delete_fragment(request, fragment_id: int):
    fragment = get_object_or_404(AudioFragment, pk=fragment_id)
    audio = fragment.audio

    if audio.user and audio.user != request.user and not request.user.is_staff:
        return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)

    fragment_index = fragment.fragment_index
    fragment.delete()

    # пересобираем общий текст
    full_text = " ".join(
        audio.fragments.order_by('fragment_index').values_list('fragment_text', flat=True)
    ).strip()
    audio.text = full_text
    audio.save(update_fields=['text'])

    AudioLog.objects.create(
        user=request.user,
        audio=audio,
        action='delete_fragment',
        info={'fragment_index': fragment_index},
    )

    return JsonResponse({'success': True, 'audio_text': audio.text})


# ============================
#   У Д А Л Е Н И Е  А У Д И О  (AJAX)
# ============================
@login_required
@require_POST
def delete_audio(request, audio_id: int):
    audio = get_object_or_404(Audio, pk=audio_id)

    if audio.user and audio.user != request.user and not request.user.is_staff:
        return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)

    AudioLog.objects.create(
        user=request.user,
        audio=audio,
        action='delete_audio',
        info={},
    )

    audio.delete()
    return JsonResponse({'success': True})
