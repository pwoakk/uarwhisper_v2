from django.urls import path
from . import views

urlpatterns = [
    path('', views.MainView.as_view(), name='main'),
    path('audio/', views.AudioListView.as_view(), name='audio_list'),
    path('audio/upload/', views.upload_audio, name='upload_audio'),
    path('audio/upload/legacy/', views.upload_audio, name='audio_upload'),

    path('audio/<int:audio_id>/', views.audio_detail, name='audio_detail'),
    path('audio/<int:audio_id>/edit/', views.audio_detail, name='edit_fragments'),

    path('fragment/<int:fragment_id>/edit/', views.edit_fragment, name='fragment_edit'),
    path('fragment/<int:fragment_id>/delete/', views.delete_fragment, name='delete_fragment'),
    path('audio/<int:audio_id>/delete/', views.delete_audio, name='delete_audio'),

    # логи (все, с фильтрами)
    path('logs/', views.AudioLogListView.as_view(), name='audio_logs'),

    # логи конкретного аудио
    path('audio/<int:audio_id>/logs/', views.AudioLogListView.as_view(), name='audio_logs_for_audio'),
]
