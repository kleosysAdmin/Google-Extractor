from rest_framework import status
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from django.utils import timezone
from datetime import timedelta
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse

from .serializers import UserRegistrationSerializer

@api_view(['POST'])
@permission_classes([AllowAny])
def register_user(request):
  
    # API endpoint for user registration
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response({
            "status": "success",
            "message": "User registered successfully",
            "user_id": user.users_id,
            "phone_number": user.users_phone_number
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@csrf_exempt
@require_http_methods(["GET"])
def session_status(request):
    # API endpoint to check if the current session is valid
    if not request.session.get('user_id'):
        return JsonResponse({'expired': True, 'message': 'No active session'}, status=401)
    # Check if session has expired (2 hours)
    login_time_str = request.session.get('login_time')
    if login_time_str:
        try:
            from datetime import datetime
            login_time = datetime.fromisoformat(login_time_str.replace('Z', '+00:00'))
            current_time = timezone.now()
            # Check if more than 2 hours have passed
            if current_time - login_time > timedelta(hours=2):
                # Session expired, clear it
                request.session.flush()
                return JsonResponse({'expired': True, 'message': 'Session expired'}, status=401)
        except (ValueError, TypeError):
            # Invalid login time format, consider session expired
            request.session.flush()
            return JsonResponse({'expired': True, 'message': 'Invalid session data'}, status=401)
    return JsonResponse({
        'expired': False, 
        'message': 'Session is valid',
        'session_key': request.session.get('session_key')
    })

@csrf_exempt

@require_http_methods(["POST"])

def session_reset(request):


    # API endpoint to reset the session timer (called on user activity)
    if not request.session.get('user_id'):

        return JsonResponse({'error': 'No active session'}, status=401)

    # Update the login time to extend the session

    request.session['login_time'] = timezone.now().isoformat()

    request.session.save()

    return JsonResponse({'success': True, 'message': 'Session timer reset'})
 

