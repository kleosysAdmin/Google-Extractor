from django.urls import path
from apps.google_company_extractor import views
from apps.google_company_extractor import api_views # Import API views



urlpatterns = [
    # --- Web Page URLs ---
    # These URLs serve the HTML pages for user interaction.
    path('bulk/', views.bulk_search_view, name='bulk_search'),
    path('status/<int:pk>/', views.search_status_view, name='search_status'),
    path('result/<int:pk>/', views.result_view, name='result'),
    path('bulk/status/<int:job_pk>/', views.bulk_status_view, name='bulk_status'),
    path('bulk/download/csv/<int:job_pk>/', views.download_csv_view, name='download_csv'),
    path('bulk/download/xlsx/<int:job_pk>/', views.download_xlsx_view, name='download_xlsx'),
    path('result/download/csv/<int:pk>/', views.download_single_csv_view, name='download_single_csv'),
    path('result/download/xlsx/<int:pk>/', views.download_single_xlsx_view, name='download_single_xlsx'),
    path('results/', views.company_extractor_results, name='company_extractor_results'),
    path('api/search/start/', api_views.StartSearchAPI.as_view(), name='api_start_search'),
    path('api/status/<int:pk>/', api_views.SearchStatusAPI.as_view(), name='api_search_status'),
    # path('api/bulk/start/', api_views.StartBulkSearchAPI.as_view(), name='api_start_bulk_search'),
    path('api/bulk/status/<int:job_pk>/', api_views.BulkStatusAPI.as_view(), name='api_bulk_status'),
    path('api/bulk/status/all/', api_views.BulkStatusAllAPI.as_view(), name='api_bulk_status_all'),


    # --- NEW URL PATTERN ---
    path('api/resolve/<int:pk>/', api_views.ResolveDisambiguationAPI.as_view(), name='api_resolve_disambiguation'),
    
    path('api/bulk/start/', api_views.StartBulkSearchAPI.as_view(), name='api_start_bulk_search'),
]