from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('companies/', views.company_list, name='company_list'),
    path('company/<int:company_id>/', views.company_detail, name='company_detail'),
    path('extract/', views.extract_company_data, name='extract_data'),
    path('export/<str:export_format>/', views.export_company_data, name='export_data'),
]