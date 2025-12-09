import logging
import threading
from django.db import OperationalError, ProgrammingError
from .models import SubscriptionPlan

# Get an instance of a logger
logger = logging.getLogger(__name__)

def create_default_plan():
    """
    Creates a default subscription plan if no plans exist.
    This function is designed to be called after a delay on app startup.
    """
    try:
        # Check if any subscription plan already exists.
        if not SubscriptionPlan.objects.exists():
            logger.info("No subscription plans found. Creating a default 'Basic' plan.")
            SubscriptionPlan.objects.create(
                subscription_plan_name="Basic Plan",
                subscription_plan_type="CREDIT",
                subscription_plan_description="A default basic plan with 100 credits.",
                subscription_plan_price=0.00,
                subscription_plan_credits=0,
                subscription_plan_has_gmb_access=True,
                subscription_plan_has_company_access=True,
                subscription_plan_has_google_search_access=True,
                subscription_plan_is_active=True
            )
            logger.info("Default 'Basic' plan created successfully.")
        else:
            logger.info("Subscription plans already exist. Skipping default plan creation.")
    except (OperationalError, ProgrammingError) as e:
        # This can happen if the database is not ready or migrations haven't run
        logger.warning(f"Could not create default plan due to a database issue: {e}. This might be expected during migrations.")
    except Exception as e:
        logger.error(f"An unexpected error occurred while creating the default subscription plan: {e}", exc_info=True)