from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


# ============================
#   М О Д Е Л Ь  А У Д И О
# ============================
class Audio(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='Пользователь',
        related_name='audios'
    )
    audio_file = models.FileField(
        upload_to='audio_files/',
        verbose_name='Аудио файл'
    )
    text = models.TextField(
        blank=True,
        verbose_name='Полный текст (из всех фрагментов)'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата загрузки'
    )

    class Meta:
        verbose_name = 'Аудио файл'
        verbose_name_plural = 'Аудио файлы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Audio #{self.pk} — {self.audio_file.name}'


# ============================
#   М О Д Е Л Ь  Ф Р А Г М Е Н Т А
# ============================
class AudioFragment(models.Model):
    audio = models.ForeignKey(
        Audio,
        on_delete=models.CASCADE,
        related_name='fragments',
        verbose_name='Исходный файл',
    )
    fragment_index = models.IntegerField(
        verbose_name='Номер фрагмента'
    )
    fragment_file = models.FileField(
        upload_to='audio_fragments/',
        verbose_name='Файл фрагмента'
    )
    fragment_text = models.TextField(
        blank=True,
        default='',
        verbose_name='Текст фрагмента'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Аудио фрагмент'
        verbose_name_plural = 'Аудио фрагменты'
        ordering = ['fragment_index']

    def __str__(self):
        return f'Audio #{self.audio_id} / Фрагмент {self.fragment_index}'


# ============================
#   М О Д Е Л Ь  Л О Г О В
# ============================
class AudioLog(models.Model):
    ACTION_CHOICES = [
        ('upload', 'Загрузка аудио'),
        ('split', 'Нарезка на фрагменты'),
        ('transcribe', 'Расшифровка фрагмента'),
        ('edit_fragment', 'Редактирование фрагмента'),
        ('delete_fragment', 'Удаление фрагмента'),
        ('delete_audio', 'Удаление аудио'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Пользователь',
        related_name='audio_logs'
    )
    audio = models.ForeignKey(
        Audio,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='Аудио файл',
        related_name='logs'
    )
    fragment = models.ForeignKey(
        AudioFragment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='Фрагмент',
        related_name='logs'
    )

    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES,
        verbose_name='Действие'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата'
    )
    info = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Доп. информация'
    )

    class Meta:
        verbose_name = 'Лог аудио'
        verbose_name_plural = 'Логи аудио'
        ordering = ['-created_at']

    def __str__(self):
        return (
            f'[{self.created_at:%Y-%m-%d %H:%M:%S}] '
            f'{self.get_action_display()} '
            f'(audio={self.audio_id}, fragment={self.fragment_id})'
        )
