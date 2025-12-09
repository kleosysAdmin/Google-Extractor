from django.urls import path
from . import views

app_name = "extractor"
urlpatterns = [
    path('', views.search_view, name='search'),
    path('result/<int:pk>/', views.result_view, name='result'),
    path('result/job/<int:pk>/', views.result_view, name='result_job'),
]