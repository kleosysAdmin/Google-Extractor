from django.urls import path
from . import views

app_name = 'combined_file_download'

urlpatterns = [
    path('', views.combined_download_dashboard, name='dashboard'),
    path('api/create/', views.create_combined_search, name='create_combined'),
    path('api/searches/', views.get_combined_searches, name='get_combined_searches'),
    path('api/download/<uuid:combined_id>/', views.download_combined_csv, name='download_combined'),
]