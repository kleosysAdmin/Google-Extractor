from django.shortcuts import render, redirect, get_object_or_404
from apps.extractor_user_login.models import User
from django.utils import timezone
from datetime import timedelta
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import logging
from django.views import View

# Get an instance of a logger
logger = logging.getLogger(__name__)

from .models import SubscriptionPlan, UserSubscription, BillingInformation, PaymentInformation

def admin_dashboard(request):
    """Admin dashboard view"""
    try:
        # Statistics
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        total_plans = SubscriptionPlan.objects.count()
        active_plans = SubscriptionPlan.objects.filter(subscription_plan_is_active=True).count()
        active_subscriptions = UserSubscription.objects.filter(user_subscription_is_active=True).count()
        
        # Monthly subscriptions
        month_ago = timezone.now() - timedelta(days=30)
        monthly_subs = UserSubscription.objects.filter(user_subscription_created_at__gte=month_ago).count()
        
        context = {
            'total_users': total_users,
            'active_users': active_users,
            'total_plans': total_plans,
            'active_plans': active_plans,
            'active_subscriptions': active_subscriptions,
            'monthly_subs': monthly_subs,
        }
        
        logger.info(f"Dashboard loaded - Users: {total_users}, Plans: {total_plans}")
        return render(request, 'subscriptions/dashboard.html', context)
        
    except Exception as e:
        logger.error(f"Error in admin_dashboard: {str(e)}")
        messages.error(request, f'Error loading dashboard: {str(e)}')
        return render(request, 'subscriptions/dashboard.html', {})

def plan_list(request):
    """Plan list view"""
    try:
        plans = SubscriptionPlan.objects.all().order_by('-subscription_plan_created_at')
        logger.info(f"Plan list loaded with {plans.count()} plans")
        return render(request, 'subscriptions/plan_list.html', {'plans': plans})
    except Exception as e:
        logger.error(f"Error in plan_list: {str(e)}")
        messages.error(request, f'Error loading plans: {str(e)}')
        return render(request, 'subscriptions/plan_list.html', {'plans': []})

@csrf_exempt
def create_plan(request):
    """Create plan view - handles both AJAX and regular form submissions"""
    logger.info(f"create_plan called - Method: {request.method}")
    
    if request.method == 'POST':
        try:
            # Check if it's an AJAX request
            is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            
            if is_ajax:
                logger.info("Processing AJAX request")
                try:
                    data = json.loads(request.body)
                    logger.info(f"Received AJAX data: {data}")
                except json.JSONDecodeError as e:
                    logger.error(f"JSON decode error: {str(e)}")
                    return JsonResponse({
                        'success': False,
                        'message': 'Invalid JSON data'
                    }, status=400)
                
                # Extract data from AJAX request
                plan_name = data.get('subscription_plan_name', '').strip()
                plan_type = data.get('subscription_plan_type')
                description = data.get('subscription_plan_description', '').strip()
                price = data.get('subscription_plan_price', 0)
                
            else:
                # Regular form submission
                logger.info("Processing regular form submission")
                plan_name = request.POST.get('subscription_plan_name', '').strip()
                plan_type = request.POST.get('subscription_plan_type')
                description = request.POST.get('subscription_plan_description', '').strip()
                price = request.POST.get('subscription_plan_price', 0)
            
            # Validation
            if not plan_name:
                error_msg = 'Plan name is required'
                if is_ajax:
                    return JsonResponse({'success': False, 'message': error_msg})
                else:
                    messages.error(request, error_msg)
                    return redirect('subscriptions:create_plan')
            
            if not plan_type:
                error_msg = 'Plan type is required'
                if is_ajax:
                    return JsonResponse({'success': False, 'message': error_msg})
                else:
                    messages.error(request, error_msg)
                    return redirect('subscriptions:create_plan')
            
            try:
                price = float(price)
                if price < 0:
                    error_msg = 'Price must be a positive number'
                    if is_ajax:
                        return JsonResponse({'success': False, 'message': error_msg})
                    else:
                        messages.error(request, error_msg)
                        return redirect('subscriptions:create_plan')
            except (ValueError, TypeError):
                error_msg = 'Invalid price format'
                if is_ajax:
                    return JsonResponse({'success': False, 'message': error_msg})
                else:
                    messages.error(request, error_msg)
                    return redirect('subscriptions:create_plan')
            
            # Create plan object
            plan = SubscriptionPlan(
                subscription_plan_name=plan_name,
                subscription_plan_type=plan_type,
                subscription_plan_description=description,
                subscription_plan_price=price,
            )
            
            # Handle checkboxes for both AJAX and form submissions
            if is_ajax:
                plan.subscription_plan_has_gmb_access = data.get('subscription_plan_has_gmb_access', False)
                plan.subscription_plan_has_company_access = data.get('subscription_plan_has_company_access', False)
                plan.subscription_plan_has_google_search_access = data.get('subscription_plan_has_google_search_access', False)
            else:
                plan.subscription_plan_has_gmb_access = request.POST.get('subscription_plan_has_gmb_access') == 'on'
                plan.subscription_plan_has_company_access = request.POST.get('subscription_plan_has_company_access') == 'on'
                plan.subscription_plan_has_google_search_access = request.POST.get('subscription_plan_has_google_search_access') == 'on'
            
            # Handle plan type specific fields
            if plan_type == 'CREDIT':
                if is_ajax:
                    credits = data.get('subscription_plan_credits', 0)
                else:
                    credits = request.POST.get('subscription_plan_credits', 0)
                
                try:
                    plan.subscription_plan_credits = int(credits)
                    if plan.subscription_plan_credits < 0:
                        error_msg = 'Credits must be a positive number'
                        if is_ajax:
                            return JsonResponse({'success': False, 'message': error_msg})
                        else:
                            messages.error(request, error_msg)
                            return redirect('subscriptions:create_plan')
                except (ValueError, TypeError):
                    error_msg = 'Invalid credits format'
                    if is_ajax:
                        return JsonResponse({'success': False, 'message': error_msg})
                    else:
                        messages.error(request, error_msg)
                        return redirect('subscriptions:create_plan')
                        
            elif plan_type == 'FIXED':
                # Set default values for fixed plan
                if is_ajax:
                    plan.subscription_plan_gmb_searches = int(data.get('subscription_plan_gmb_searches', 0))
                    plan.subscription_plan_company_searches = int(data.get('subscription_plan_company_searches', 0))
                    plan.subscription_plan_google_searches = int(data.get('subscription_plan_google_searches', 0))
                else:
                    plan.subscription_plan_gmb_searches = int(request.POST.get('subscription_plan_gmb_searches', 0))
                    plan.subscription_plan_company_searches = int(request.POST.get('subscription_plan_company_searches', 0))
                    plan.subscription_plan_google_searches = int(request.POST.get('subscription_plan_google_searches', 0))
            
            # Save the plan
            plan.save()
            logger.info(f"Plan created successfully: {plan_name} (ID: {plan.subscription_plan_id})")
            
            if is_ajax:
                return JsonResponse({
                    'success': True,
                    'message': f'Plan "{plan_name}" created successfully!',
                    'plan_id': plan.subscription_plan_id
                })
            else:
                messages.success(request, f'Plan "{plan_name}" created successfully!')
                return redirect('subscriptions:plan_list')
                
        except Exception as e:
            error_msg = f'Error creating plan: {str(e)}'
            logger.error(error_msg)
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': error_msg
                }, status=500)
            else:
                messages.error(request, error_msg)
                return redirect('subscriptions:create_plan')
    
    # GET request - return empty form
    logger.info("GET request for create_plan")
    return render(request, 'subscriptions/create_plan.html')

@csrf_exempt
def get_plans_data(request):
    """API endpoint to get plans data for DataTable"""
    logger.info("get_plans_data API called")
    
    try:
        plans = SubscriptionPlan.objects.all().order_by('-subscription_plan_created_at')
        
        plans_data = []
        for plan in plans:
            plans_data.append({
                'id': plan.subscription_plan_id,
                'name': plan.subscription_plan_name,
                'type': plan.subscription_plan_type,
                'price': float(plan.subscription_plan_price),
                'credits': plan.subscription_plan_credits,
                'gmb_searches': plan.subscription_plan_gmb_searches,
                'company_searches': plan.subscription_plan_company_searches,
                'google_searches': plan.subscription_plan_google_searches,
                'has_gmb_access': plan.subscription_plan_has_gmb_access,
                'has_company_access': plan.subscription_plan_has_company_access,
                'has_google_search_access': plan.subscription_plan_has_google_search_access,
                'is_active': plan.subscription_plan_is_active,
                'created_at': plan.subscription_plan_created_at.strftime('%Y-%m-%d %H:%M:%S'),
            })
        
        logger.info(f"Returning {len(plans_data)} plans")
        return JsonResponse({'data': plans_data})
        
    except Exception as e:
        error_msg = f'Error fetching plans data: {str(e)}'
        logger.error(error_msg)
        return JsonResponse({'error': error_msg}, status=500)

@csrf_exempt
def edit_plan(request, plan_id):
    """Edit plan view - handles both AJAX and regular form submissions"""
    logger.info(f"edit_plan called for plan ID: {plan_id} - Method: {request.method}")
    
    try:
        plan = get_object_or_404(SubscriptionPlan, subscription_plan_id=plan_id)
        
        if request.method == 'POST':
            try:
                # Check if it's an AJAX request
                is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
                
                if is_ajax:
                    logger.info("Processing AJAX edit request")
                    # For AJAX requests, get data from request body
                    try:
                        data = json.loads(request.body)
                    except json.JSONDecodeError:
                        # If not JSON, get from form data
                        data = request.POST.dict()
                else:
                    # Regular form submission
                    data = request.POST.dict()
                
                # Extract and validate data
                plan_name = data.get('subscription_plan_name', '').strip()
                plan_type = data.get('subscription_plan_type')
                description = data.get('subscription_plan_description', '').strip()
                price = data.get('subscription_plan_price', 0)
                
                # Validation
                if not plan_name:
                    error_msg = 'Plan name is required'
                    if is_ajax:
                        return JsonResponse({'success': False, 'message': error_msg})
                    else:
                        messages.error(request, error_msg)
                        return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
                
                if not plan_type:
                    error_msg = 'Plan type is required'
                    if is_ajax:
                        return JsonResponse({'success': False, 'message': error_msg})
                    else:
                        messages.error(request, error_msg)
                        return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
                
                try:
                    price = float(price)
                    if price < 0:
                        error_msg = 'Price must be a positive number'
                        if is_ajax:
                            return JsonResponse({'success': False, 'message': error_msg})
                        else:
                            messages.error(request, error_msg)
                            return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
                except (ValueError, TypeError):
                    error_msg = 'Invalid price format'
                    if is_ajax:
                        return JsonResponse({'success': False, 'message': error_msg})
                    else:
                        messages.error(request, error_msg)
                        return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
                
                # Update plan object
                plan.subscription_plan_name = plan_name
                plan.subscription_plan_type = plan_type
                plan.subscription_plan_description = description
                plan.subscription_plan_price = price
                
                # Handle checkboxes
                if is_ajax:
                    plan.subscription_plan_has_gmb_access = data.get('subscription_plan_has_gmb_access', False)
                    plan.subscription_plan_has_company_access = data.get('subscription_plan_has_company_access', False)
                    plan.subscription_plan_has_google_search_access = data.get('subscription_plan_has_google_search_access', False)
                    plan.subscription_plan_is_active = data.get('plans_is_active', True)
                else:
                    plan.subscription_plan_has_gmb_access = data.get('subscription_plan_has_gmb_access') == 'on'
                    plan.subscription_plan_has_company_access = data.get('subscription_plan_has_company_access') == 'on'
                    plan.subscription_plan_has_google_search_access = data.get('subscription_plan_has_google_search_access') == 'on'
                    plan.subscription_plan_is_active = data.get('plans_is_active', 'true') == 'true'
                
                # Handle plan type specific fields
                if plan_type == 'CREDIT':
                    credits = data.get('subscription_plan_credits', 0)
                    try:
                        plan.subscription_plan_credits = int(credits)
                        if plan.subscription_plan_credits < 0:
                            error_msg = 'Credits must be a positive number'
                            if is_ajax:
                                return JsonResponse({'success': False, 'message': error_msg})
                            else:
                                messages.error(request, error_msg)
                                return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
                    except (ValueError, TypeError):
                        error_msg = 'Invalid credits format'
                        if is_ajax:
                            return JsonResponse({'success': False, 'message': error_msg})
                        else:
                            messages.error(request, error_msg)
                            return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
                        
                    plan.subscription_plan_gmb_searches = 0
                    plan.subscription_plan_company_searches = 0
                    plan.subscription_plan_google_searches = 0
                    
                elif plan_type == 'FIXED':
                    plan.subscription_plan_gmb_searches = int(data.get('subscription_plan_gmb_searches', 0))
                    plan.subscription_plan_company_searches = int(data.get('subscription_plan_company_searches', 0))
                    plan.subscription_plan_google_searches = int(data.get('subscription_plan_google_searches', 0))
                    plan.subscription_plan_credits = 0
                
                # Save the plan
                plan.save()
                logger.info(f"Plan updated successfully: {plan_name} (ID: {plan_id})")
                
                if is_ajax:
                    return JsonResponse({
                        'success': True,
                        'message': f'Plan "{plan_name}" updated successfully!',
                        'plan_id': plan.subscription_plan_id
                    })
                else:
                    messages.success(request, f'Plan "{plan_name}" updated successfully!')
                    return redirect('subscriptions:plan_list')
                
            except Exception as e:
                error_msg = f'Error updating plan: {str(e)}'
                logger.error(error_msg)
                
                if is_ajax:
                    return JsonResponse({
                        'success': False,
                        'message': error_msg
                    }, status=500)
                else:
                    messages.error(request, error_msg)
        
        # GET request - return plan data for AJAX or render form
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            # Return plan data as JSON for AJAX requests
            plan_data = {
                'id': plan.subscription_plan_id,
                'name': plan.subscription_plan_name,
                'type': plan.subscription_plan_type,
                'price': float(plan.subscription_plan_price),
                'description': plan.subscription_plan_description,
                'credits': plan.subscription_plan_credits,
                'gmb_searches': plan.subscription_plan_gmb_searches,
                'company_searches': plan.subscription_plan_company_searches,
                'google_searches': plan.subscription_plan_google_searches,
                'has_gmb_access': plan.subscription_plan_has_gmb_access,
                'has_company_access': plan.subscription_plan_has_company_access,
                'has_google_search_access': plan.subscription_plan_has_google_search_access,
                'is_active': plan.subscription_plan_is_active,
            }
            return JsonResponse(plan_data)
        else:
            # Regular GET request - render edit form
            return render(request, 'subscriptions/edit_plan.html', {'plan': plan})
        
    except Exception as e:
        error_msg = f'Error loading plan for editing: {str(e)}'
        logger.error(error_msg)
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'message': error_msg
            }, status=500)
        else:
            messages.error(request, error_msg)
            return redirect('subscriptions:plan_list')

@csrf_exempt
def delete_plan(request, plan_id):
    """Delete plan permanently - FIXED VERSION"""
    logger.info(f"delete_plan called for plan ID: {plan_id} - Method: {request.method}")
    
    try:
        plan = get_object_or_404(SubscriptionPlan, subscription_plan_id=plan_id)
        plan_name = plan.subscription_plan_name
        
        if request.method == 'POST':
            # Permanent delete
            plan.delete()
            
            logger.info(f"Plan deleted permanently: {plan_name} (ID: {plan_id})")
            
            # Check if it's an AJAX request
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': f'Plan "{plan_name}" deleted successfully!'
                })
            else:
                messages.success(request, f'Plan "{plan_name}" deleted successfully!')
                return redirect('subscriptions:plan_list')
        else:
            # If not POST method, return error
            error_msg = 'Invalid request method'
            logger.warning(f"Invalid method for delete_plan: {request.method}")
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'message': error_msg
                }, status=405)
            else:
                messages.error(request, error_msg)
                return redirect('subscriptions:plan_list')
        
    except Exception as e:
        error_msg = f'Error deleting plan: {str(e)}'
        logger.error(error_msg)
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'message': error_msg
            }, status=500)
        else:
            messages.error(request, error_msg)
            return redirect('subscriptions:plan_list')

# View 1: Plan List
class PlanListView(View):
    def get(self, request, *args, **kwargs):
        # Naye model se active plans fetch karein
        plans = SubscriptionPlan.objects.filter(
            subscription_plan_is_active=True, 
            subscription_plan_is_deleted=False
        ).order_by('subscription_plan_price')
        
        context = {'plans': plans}
        return render(request, 'subscriptions/plans.html', context)

class BillingInfoView(View):
    def get(self, request, *args, **kwargs):
        # User ne kaunsa plan chuna hai, use session mein store karein
        plan_id = request.GET.get('plan_id')
        if plan_id:
            request.session['selected_plan_id'] = plan_id
        
        # Check if user is logged in
        user_id = request.session.get('user_id')
        if not user_id:
            messages.error(request, "You must be logged in to subscribe to a plan.")
            return redirect('login') # Assuming 'login' is the name of your login URL

        # Get existing billing data from session to pre-fill the form
        billing_data = request.session.get('billing_data', {})
        context = {'billing_data': billing_data}

        return render(request, 'subscriptions/payment_step_1.html', context)
    
    def post(self, request, *args, **kwargs):
        # Updated to match renamed billing_information_* fields
        billing_data = {
            key: request.POST.get(key)
            for key in request.POST
            if key != 'csrfmiddlewaretoken'
        }
        request.session['billing_data'] = billing_data
        return redirect('subscriptions:payment_step_2')


class PaymentInfoView(View):
    def get(self, request, *args, **kwargs):
        billing_data = request.session.get('billing_data')
        if not billing_data:
            return redirect('subscriptions:payment_step_1')
        
        # Prepare context data for the payment step
        address = f"{billing_data.get('billing_information_address_1', '')}, {billing_data.get('billing_information_city', '')}"
        context = {
            'name': f"{billing_data.get('billing_information_first_name', '')} {billing_data.get('billing_information_last_name', '')}",
            'email': billing_data.get('billing_information_email', ''),
            'phone': billing_data.get('billing_information_phone_number', ''),
            'address': address
        }
        return render(request, 'subscriptions/payment_step_2.html', context)
    

    def post(self, request, *args, **kwargs):
        # --- Retrieve session data ---
        billing_data = request.session.get('billing_data')
        plan_id = request.session.get('selected_plan_id')
        user_id = request.session.get('user_id')

        if not all([billing_data, plan_id, user_id]):
            messages.error(request, "Your session has expired. Please start again.")
            return redirect('subscriptions:plan_list')

        try:
            # --- Get the logged-in user ---
            user = User.objects.get(users_id=user_id)

            # --- Get the selected plan ---
            plan = SubscriptionPlan.objects.get(subscription_plan_id=plan_id)

            # --- Save or update billing information ---
            BillingInformation.objects.update_or_create(
                billing_information_user=user,
                defaults={
                    'billing_information_first_name': billing_data.get('billing_information_first_name'),
                    'billing_information_last_name': billing_data.get('billing_information_last_name'),
                    'billing_information_email': billing_data.get('billing_information_email'),
                    'billing_information_phone_number': billing_data.get('billing_information_phone_number'),
                    'billing_information_gstin': billing_data.get('billing_information_gstin'),
                    'billing_information_company': billing_data.get('billing_information_company'),
                    'billing_information_country': billing_data.get('billing_information_country'),
                    'billing_information_state': billing_data.get('billing_information_state'),
                    'billing_information_city': billing_data.get('billing_information_city'),
                    'billing_information_postal_code': billing_data.get('billing_information_postal_code'),
                    'billing_information_address_1': billing_data.get('billing_information_address_1'),
                    'billing_information_address_2': billing_data.get('billing_information_address_2'),
                }
            )

            # --- Create or update User Subscription ---
            user_subscription, created = UserSubscription.objects.update_or_create(
                user_subscription_user=user,
                defaults={
                    'user_subscription_plan': plan,
                    'user_subscription_is_active': True,
                    'user_subscription_credits_used': 0,
                    'user_subscription_gmb_searches_used': 0,
                    'user_subscription_company_searches_used': 0,
                    'user_subscription_google_searches_used': 0,
                }
            )

            # --- Save Payment Information ---
            card_number = request.POST.get('card_number', '').replace(' ', '')
            expiry_month = request.POST.get('expiry_month')
            expiry_year = request.POST.get('expiry_year')
            cvv = request.POST.get('cvv')

            # Mask card number and CVV before saving (for security)
            masked_card_number = f"{'*' * 12}{card_number[-4:]}" if len(card_number) >= 4 else card_number
            masked_cvv = '***'

            PaymentInformation.objects.create(
                payment_information_user=user,
                payment_information_card_number=masked_card_number,
                payment_information_expiry_month=expiry_month,
                payment_information_expiry_year=expiry_year,
                payment_information_cvv=masked_cvv,
                payment_information_created_at=timezone.now()
            )

            # --- Save user subscription ID for confirmation page ---
            request.session['user_subscription_id'] = user_subscription.user_subscription_id

            # --- Success message ---
            messages.success(request, "Your subscription has been activated successfully!")

        except User.DoesNotExist:
            messages.error(request, "User not found. Please log in and try again.")
            return redirect('login')

        except SubscriptionPlan.DoesNotExist:
            messages.error(request, "Selected plan not found. Please select a valid plan.")
            return redirect('subscriptions:plan_list')

        except Exception as e:
            logger.error(f"Error in payment processing for user {user_id}: {e}", exc_info=True)
            messages.error(request, "An unexpected error occurred during payment. Please contact support.")
            return redirect('subscriptions:plan_list')

        # --- Redirect to confirmation step ---
        return redirect('subscriptions:payment_step_3')


# View 4: Confirmation
class ConfirmationView(View):
    def get(self, request, *args, **kwargs):
        user_subscription_id = request.session.get('user_subscription_id')
        
        if not user_subscription_id:
            messages.error(request, "No subscription information found.")
            return redirect('subscriptions:plan_list')

        try:
            user_subscription = UserSubscription.objects.get(user_subscription_id=user_subscription_id)
            
            # Calculate next billing date (assuming 30 days from last update)
            next_billing_date = user_subscription.user_subscription_updated_at + timedelta(days=30)
            
            context = {
                'plan_name': user_subscription.user_subscription_plan.subscription_plan_name,
                'order_summary': f"Amount: ${user_subscription.user_subscription_plan.subscription_plan_price}",
                'next_billing_date': next_billing_date.strftime('%B %d, %Y'),
            }
        except UserSubscription.DoesNotExist:
            messages.error(request, "Subscription details not found.")
            return redirect('subscriptions:plan_list')

        # Clear the session data after successful processing
        session_keys_to_clear = ['billing_data', 'selected_plan_id', 'user_subscription_id']
        for key in session_keys_to_clear:
            if key in request.session:
                del request.session[key]
        
        return render(request, 'subscriptions/payment_step_3.html', context)