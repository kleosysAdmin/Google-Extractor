from django.urls import path
from . import views

# --- Normal API Views ---
from . import api_view

# --- Primary API Views (aliased to avoid name conflicts) ---
from .older_approaches import api_view_primary as primary_api_view

# Consolidate imports for clarity
from .api_view import (
    DashboardDataAPIView,
    SearchJobCreateAPIView,
    MultiSearchJobCreateAPIView,
    SearchJobDetailAPIView,
    SearchJobFetchMoreAPIView,
    SearchJobRestartAPIView,
    AllExtractorsBulkSearchAPI
)

# Note: SearchJobListAPIView is only in the primary set of URLs, so it's imported from there. 
from .older_approaches.api_view_primary import SearchJobListAPIView as PrimarySearchJobListAPIView

app_name = 'google_search_extractor'

urlpatterns = [
    # ===================================================================
    # UI Views
    # ===================================================================
    path('', views.dashboard_view, name='dashboard'),
    path('search/', views.new_search_view, name='new_search'),
    path('job/<int:pk>/', views.job_detail_view, name='job_detail'),
    path('results/search-extractor/', views.search_extractor_results_view, name='search_extractor_results'),

    # ===================================================================
    # Normal API Endpoints
    # ===================================================================
    path('api/dashboard/', api_view.DashboardDataAPIView.as_view(), name='api_dashboard_data'),
    path('api/jobs/', api_view.SearchJobCreateAPIView.as_view(), name='api_job_create'),
    path('api/jobs/multi/', api_view.MultiSearchJobCreateAPIView.as_view(), name='api_job_create_multi'),
    path('api/jobs/<int:pk>/', api_view.SearchJobDetailAPIView.as_view(), name='api_job_detail'),
    path('api/jobs/<int:pk>/fetch_more/', api_view.SearchJobFetchMoreAPIView.as_view(), name='api_job_fetch_more'),
    path('api/jobs/<int:pk>/restart/', api_view.SearchJobRestartAPIView.as_view(), name='api_job_restart'),
    path('api/bulk/all/', api_view.AllExtractorsBulkSearchAPI.as_view(), name='api_bulk_all_extractors'),
    path('api/company-extractor/start/', views.start_company_extractor, name='start_company_extractor'),
    path('api/company-extractor/bulk-start/', views.start_bulk_company_extractor, name='start_bulk_company_extractor'),

    # ===================================================================
    # Primary API Endpoints (with /primary/ prefix)
    # ===================================================================
    path('primary/api/dashboard/', primary_api_view.DashboardDataAPIView.as_view(), name='primary_api_dashboard_data'),
    path('primary/api/jobs/', primary_api_view.SearchJobCreateAPIView.as_view(), name='primary_api_job_create'),
    path('primary/api/jobs/list/', primary_api_view.SearchJobListAPIView.as_view(), name='primary_api_job_list'),
    path('primary/api/jobs/<int:pk>/', primary_api_view.SearchJobDetailAPIView.as_view(), name='primary_api_job_detail'),
    path('primary/api/jobs/<int:pk>/fetch_more/', primary_api_view.SearchJobFetchMoreAPIView.as_view(), name='primary_api_job_fetch_more'),
    path('primary/api/jobs/multi/', primary_api_view.MultiSearchJobCreateAPIView.as_view(), name='primary_api_job_create_multi'),

    # ===================================================================
    # Utility URLs
    # ===================================================================
    path('export/job/<int:pk>/', views.export_csv, name='export_job_csv'),
    path('export/batch/<uuid:batch_id>/', views.export_batch_csv, name='export_batch_csv'),
]
