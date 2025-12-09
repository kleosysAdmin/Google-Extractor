from django.urls import path
from . import views 
from . import api_views

urlpatterns = [
    # Core Auth Views
    path('', views.login_page_view, name='login'), # The actual login page
    path('logout/', views.logout_view, name='logout'),

    # Role-Based Dashboard Views 
    path('dashboard/admin/', views.admin_dashboard_view, name='admin-dashboard'),
    path('dashboard/gmb/', views.gmb_dashboard_view, name='gmb-dashboard'),
    path('dashboard/search/', views.search_dashboard_view, name='search-dashboard'),
    path('dashboard/company/', views.company_dashboard_view, name='company-dashboard'),
    
    # API endpoints
    path('api/register/', api_views.register_user, name='api-register'),
    path('api/session-status/', api_views.session_status, name='api-session-status'),
    path('api/session-reset/', api_views.session_reset, name='api-session-reset'),
]