from django.urls import path
from .views import scrape_view, scrape,start_scrape_task

urlpatterns = [
    path('scrapeer/', scrape_view, name='scrape'),
    path('scrape/', scrape, name='gmbscrape'),
    path('api/start-scrape/', start_scrape_task, name='start-scrape-task'),

]