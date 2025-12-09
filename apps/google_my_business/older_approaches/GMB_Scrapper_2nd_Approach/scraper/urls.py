from django.urls import path
from .views import scrape, start_scrape_task, get_leads_api, receive_lead_webhook, get_job_status, start_bulk_scrape_task, get_keywords_api, get_search_history_api, download_search_history_api, delete_search_history_api

urlpatterns = [
    # Frontend view
    path('', scrape, name='gmbscrape'),
    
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
]