"""
URL configuration for google_extractor project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.urls import path, include
from apps.extractor_user_login.views import unauthorized_view

urlpatterns = [

    path('', include('apps.extractor_user_login.urls')),
    path('unauthorized/', unauthorized_view, name='unauthorized'),

    path('subscriptions/',include('apps.subscriptions.urls')),


    path('',include('apps.google_my_business.urls')),
    path('',include('apps.google_search_extractor.urls')),
    path('',include('apps.google_company_extractor.urls')),

    path('gmb/', include('apps.google_my_business.urls')),
    path('search/', include('apps.google_search_extractor.urls')),
    path('company/', include('apps.google_company_extractor.urls')),
    path('combined/', include('apps.combined_file_download.urls')),
    
]
