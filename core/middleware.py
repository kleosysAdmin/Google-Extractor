from django.shortcuts import redirect
from django.urls import reverse, resolve, Resolver404
from django.utils import timezone
from datetime import timedelta
import re
from django.http import Http404

class AuthenticationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        
        self.public_urls = [
            r'^/login/$',
            r'^/$',
            r'^/static/',
            r'^/admin/',
            r'^/unauthorized/$',
            
           
            r'^/gmb/api/',
            r'^/search/api/',
            r'^/company/api/',

          
            r'^/api/',
        ]
   
    def __call__(self, request):
        path = request.path_info
       
        if any(re.match(pattern, path) for pattern in self.public_urls):
            return self.get_response(request)
       
        try:
            resolve(path)
        except Resolver404:
            return self.get_response(request)
       
        if not request.session.get('user_id'):
            return redirect(reverse('login'))
       
        login_time_str = request.session.get('login_time')
        if login_time_str:
            try:
                from datetime import datetime
                login_time = datetime.fromisoformat(login_time_str.replace('Z', '+00:00'))
                if timezone.now() - login_time > timedelta(hours=2):
                    request.session.flush()
                    return redirect(reverse('login'))
            except (ValueError, TypeError):
                request.session.flush()
                return redirect(reverse('login'))
       
        response = self.get_response(request)
        return response
 