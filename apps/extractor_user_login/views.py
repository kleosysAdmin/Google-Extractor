from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth.hashers import check_password, make_password
from apps.extractor_user_login.models import User
from django.utils import timezone
from core.decorators import admin_required, gmb_required, search_required, company_required
import logging
import uuid
import json
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Authentication Views

def login_page_view(request):
    if request.session.get('user_id'):
        # Redirect user to their dashboard if already logged in
        role = request.session.get('user_role')
        # All users now go to the google_search_extractor dashboard
        return redirect(reverse('search-dashboard'))
        
        # Original role-specific redirects (commented out)
        # if role == 'admin': return redirect(reverse('admin-dashboard'))
        # if role == 'gmb': return redirect(reverse('gmb-dashboard'))
        # if role == 'search': return redirect(reverse('search-dashboard'))
        # if role == 'company': return redirect(reverse('company-dashboard'))
        # return redirect(reverse('login'))

    error_message = None

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number')
        password = request.POST.get('password')
        
        try:
            user = User.objects.select_related('users_roles_keys').get(
                users_phone_number=phone_number, 
                users_is_deleted=False, 
                users_is_active=True
            )

            if user.check_password(password):
                # SUCCESS: Set session variables
                request.session['user_id'] = user.users_id 
                role_key = user.users_roles_keys.roles_keys if user.users_roles_keys else 'none'
                request.session['user_role'] = role_key
                
                # Generate a unique session key for browser storage
                session_key = str(uuid.uuid4())
                request.session['session_key'] = session_key
                request.session['login_time'] = timezone.now().isoformat()
                
                # Redirect to the search dashboard with session key in URL params for JS to capture
                return redirect(f"{reverse('search-dashboard')}?session_key={session_key}")
            else:
                error_message = "Invalid phone number or password."

        except User.DoesNotExist:
            error_message = "Invalid phone number or password."
            
        return render(request, 'login.html', {'error': error_message, 'phone_number': phone_number})

    return render(request, 'login.html')

def logout_view(request):

    # Clear all session data

    request.session.flush()

    # Return a response that will clear the session key from browser storage

    response = redirect(reverse('login'))

    response.delete_cookie('sessionid')  # Clear the session cookie

    return response
 

def unauthorized_view(request):
    # This view is hit if role_required fails
    return render(request, 'unauthorized.html', status=403)

# RBAC Protected Dashboard Views


@admin_required()
def admin_dashboard_view(request):
    return render(request, 'admin_dashboard.html')

@gmb_required()
def gmb_dashboard_view(request):
    return render(request, 'gmb_dashboard.html')

@search_required()
def search_dashboard_view(request):
    return render(request, 'google_search_extractor/dashboard.html')

@company_required()
def company_dashboard_view(request):
    return render(request, 'company_dashboard.html')