from django.urls import path
from apps.google_my_business.views import *


app_name = 'google_my_business'

urlpatterns = [
        path('leads/', BusinessLeadList.as_view(), name='lead-list'),
]

urlpatterns +=[
    # Frontend view
    path('gmb/history/', gmb_history_list_view, name='gmb_history_list'),
    path('gmb/history/<int:search_id>/', gmb_history_detail_view, name='gmb_history_detail'),
    
    # API endpoints
    path('api/start-scrape/', start_scrape_task, name='start-scrape-task'),
    path('api/start-bulk-scrape/', start_bulk_scrape_task, name='start-bulk-scrape-task'),
    path('api/all-leads/', get_leads_api, name='get-leads-api'),
    path('api/keywords/', get_keywords_api, name='get-keywords-api'),
    
    # Search History endpoints
    path('api/search-history/', get_search_history_api, name='get-search-history-api'),
    path('api/search-history/<int:search_id>/download/', download_search_history_api, name='download-search-history-api'),
    path('api/search-history/<int:search_id>/delete/', delete_search_history_api, name='delete-search-history-api'),
    
    # Webhook endpoint for the scraper to send data back
    path('api/receive-lead/', receive_lead_webhook, name='receive-lead-webhook'),
    path('api/job-status/<uuid:job_id>/', get_job_status, name='get-job-status'),
    path('api/bulk-detail/<uuid:job_id>/', get_bulk_detail_api, name='get-bulk-detail-api'),
    path('api/bulk-export/<uuid:job_id>/', bulk_export_csv_api, name='get-bulk-export-api'),
    ]