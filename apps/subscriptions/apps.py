from django.apps import AppConfig
import logging
import threading

logger = logging.getLogger(__name__)


class SubscriptionsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.subscriptions'

    def ready(self):
        from . import signals
        logger.info("Scheduling default plan creation check in 30 seconds.")
        # Run the check in a separate thread after a 30-second delay.
        threading.Timer(3.0, signals.create_default_plan).start()
