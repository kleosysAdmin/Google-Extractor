from functools import wraps
from django.shortcuts import redirect
from django.urls import reverse
from rest_framework.response import Response
from rest_framework import status
from apps.extractor_user_login.models import User
import logging

logger = logging.getLogger(__name__)

def role_required(allowed_roles=None):
    # Decorator to check if the user has one of the allowed roles.
    if allowed_roles is None:
        allowed_roles = []

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            user_id = request.session.get('user_id')
            is_api = request.path.startswith('/api/')

            # Check for authentication
            if not user_id:
                if is_api:
                    return Response({"detail": "Authentication required. Please login."}, status=status.HTTP_401_UNAUTHORIZED)
                return redirect(reverse('login')) 

            try:
                # Retrieve user and role
                user = User.objects.select_related('users_roles_keys').get(
                    users_id=user_id, 
                    users_is_deleted=False
                )
                user_role_key = user.users_roles_keys.roles_keys if user.users_roles_keys else 'none'
                request.session['user_role'] = user_role_key

                # Check for role permission
                if user_role_key not in allowed_roles:
                    logger.warning(f"Access denied: User ID {user_id} role '{user_role_key}' attempted to access {request.path}. Required: {allowed_roles}")
                    
                    if is_api:
                        return Response({
                            "detail": f"You do not have permission. Required roles: {', '.join(allowed_roles)}."
                        }, status=status.HTTP_403_FORBIDDEN)
                    
                    # Redirect non-privileged users to their home dashboard
                    if user_role_key == 'gmb':
                        return redirect(reverse('gmb-dashboard'))
                    if user_role_key == 'search':
                        return redirect(reverse('search-dashboard'))
                    if user_role_key == 'company':
                        return redirect(reverse('company-dashboard'))
                    
                    return redirect('/unauthorized/') # Fallback 403 page

                # Role check passed
                return view_func(request, *args, **kwargs)

            except User.DoesNotExist:
                # Invalid session user. Clear and redirect.
                request.session.flush()
                if is_api:
                    return Response({"detail": "Invalid user session. Please re-login."}, status=status.HTTP_401_UNAUTHORIZED)
                return redirect(reverse('login'))

            except Exception as e:
                logger.error(f"Error in role_required for {request.path}: {e}")
                if is_api:
                    return Response({"detail": "An internal error occurred."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                return redirect('/unauthorized/')

        return _wrapped_view
    return decorator

#  Convenience Decorators 
def admin_required():
    return role_required(['admin'])

def gmb_required():
    return role_required(['admin', 'gmb'])

def search_required():
    return role_required(['admin', 'search'])

def company_required():
    return role_required(['admin', 'company'])