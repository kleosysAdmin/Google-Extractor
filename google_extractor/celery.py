import os
from celery import Celery

# Set the default Django settings module for the 'celery' program.
# Replace 'google_extractor.settings' with your actual project's settings path.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'google_extractor.settings')

# Create the Celery app instance
app = Celery('google_extractor')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix in settings.py.
app.config_from_object('django.conf:settings', namespace='CELERY')

# THIS IS THE MOST IMPORTANT LINE:
# Celery will automatically discover and register tasks from all 'tasks.py'
# files in your INSTALLED_APPS.
app.autodiscover_tasks()

# Task routing configuration to separate tasks by app
app.conf.task_routes = {
    # Google Search Extractor tasks
    'apps.google_search_extractor.tasks.*': {'queue': 'gse_tasks'},
    # Google My Business tasks  
    'apps.google_my_business.tasks.*': {'queue': 'gmb_tasks'},
}

# Default queue configuration
app.conf.task_default_queue = 'default'
app.conf.task_default_exchange = 'default'
app.conf.task_default_exchange_type = 'direct'
app.conf.task_default_routing_key = 'default'

# Queue configuration
# app.conf.task_queues = {
#     'default': {
#         'routing_key': 'default',
#     },
#     'gse_tasks': {
#         'routing_key': 'gse_tasks',
#     },
#     'gmb_tasks': {
#         'routing_key': 'gmb_tasks',
#     },
# }