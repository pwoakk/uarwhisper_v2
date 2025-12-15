from django.contrib import admin
from .models import Audio, AudioFragment, AudioLog


@admin.register(Audio)
class AudioAdmin(admin.ModelAdmin):
    list_display = ('id', 'audio_file', 'user', 'created_at')
    search_fields = ('audio_file',)
    list_filter = ('user',)
    date_hierarchy = 'created_at'


@admin.register(AudioFragment)
class AudioFragmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'audio', 'fragment_index', 'created_at')
    list_filter = ('audio',)
    search_fields = ('fragment_text',)


@admin.register(AudioLog)
class AudioLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'action', 'user', 'audio', 'fragment', 'created_at')
    list_filter = ('action', 'user')
    date_hierarchy = 'created_at'
