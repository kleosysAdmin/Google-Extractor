from django.urls import path
from apps.leads.views import BusinessLeadList

urlpatterns = [
    path('leads/', BusinessLeadList.as_view(), name='lead-list'),
]