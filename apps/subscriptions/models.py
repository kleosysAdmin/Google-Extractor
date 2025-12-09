from django.db import models
from apps.extractor_user_login.models import User

# 1. Subscription Plan Model (Admin Only)
class SubscriptionPlan(models.Model):
  
    PLAN_TYPE_CHOICES = [
        ('CREDIT', 'Credit Based'),
        ('FIXED', 'Fixed Hit Based'),
    ]
    
    subscription_plan_id = models.AutoField(primary_key=True)
    subscription_plan_name = models.CharField(max_length=255)
    subscription_plan_type = models.CharField(max_length=20, choices=PLAN_TYPE_CHOICES)
    subscription_plan_description = models.TextField(null=True, blank=True)
    subscription_plan_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    # Credit based plan fields
    subscription_plan_credits = models.IntegerField(default=0)
    
    # Fixed hit based plan fields
    subscription_plan_gmb_searches = models.IntegerField(default=0)
    subscription_plan_company_searches = models.IntegerField(default=0)
    subscription_plan_google_searches = models.IntegerField(default=0)
    
    # Module access
    subscription_plan_has_gmb_access = models.BooleanField(default=False)
    subscription_plan_has_company_access = models.BooleanField(default=False)
    subscription_plan_has_google_search_access = models.BooleanField(default=False)
    
    subscription_plan_is_active = models.BooleanField(default=True)
    subscription_plan_is_deleted = models.BooleanField(default=False)
    subscription_plan_created_at = models.DateTimeField(auto_now_add=True)
    subscription_plan_updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "subscription_plans"

    def __str__(self):
        return f"{self.subscription_plan_name} ({self.subscription_plan_type})"


# 2. User Subscription Model (Admin Only)
class UserSubscription(models.Model):
    
    user_subscription_id = models.AutoField(primary_key=True)
    user_subscription_user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='subscription')
    user_subscription_plan = models.ForeignKey(SubscriptionPlan, on_delete=models.CASCADE)
    
    # Current usage tracking
    user_subscription_credits_used = models.IntegerField(default=0)
    user_subscription_gmb_searches_used = models.IntegerField(default=0)
    user_subscription_company_searches_used = models.IntegerField(default=0)
    user_subscription_google_searches_used = models.IntegerField(default=0)
    
    user_subscription_is_active = models.BooleanField(default=True)
    user_subscription_is_deleted = models.BooleanField(default=False)
    user_subscription_created_at = models.DateTimeField(auto_now_add=True)
    user_subscription_updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "user_subscriptions"

    def __str__(self):
        return f"{self.user_subscription_user.username} - {self.user_subscription_plan.subscription_plan_name}"


class BillingInformation(models.Model):
    billing_information_user = models.OneToOneField(User, on_delete=models.CASCADE)
    billing_information_first_name = models.CharField(max_length=100)
    billing_information_last_name = models.CharField(max_length=100)
    billing_information_email = models.EmailField()
    billing_information_phone_number = models.CharField(max_length=15)
    billing_information_gstin = models.CharField(max_length=15, blank=True, null=True)
    billing_information_company = models.CharField(max_length=255, blank=True, null=True)
    billing_information_country = models.CharField(max_length=100)
    billing_information_state = models.CharField(max_length=100)
    billing_information_city = models.CharField(max_length=100)
    billing_information_postal_code = models.CharField(max_length=10)
    billing_information_address_1 = models.CharField(max_length=255)
    billing_information_address_2 = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = "billing_information"
 
    def __str__(self):
        return f"Billing info for {self.user.username}"

class PaymentInformation(models.Model):
    payment_information_id = models.AutoField(primary_key=True)
    payment_information_user = models.ForeignKey(User, on_delete=models.CASCADE)
    payment_information_card_number = models.CharField(max_length=20)
    payment_information_expiry_month = models.CharField(max_length=2)
    payment_information_expiry_year = models.CharField(max_length=2)
    payment_information_cvv = models.CharField(max_length=4)
    payment_information_created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "payment_information"

    def __str__(self):
        return f"Card ending with {self.payment_information_card_number[-4:]} ({self.payment_information_user.username})"

# If no subscription is present lets create a signal entry for a basic plan
