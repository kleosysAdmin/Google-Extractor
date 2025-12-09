from django.db import models
 
# 1. Business Leads Model
class BusinessLead(models.Model):
    """
    This schema is responsible to store all the business details that are scrapped by the gmb website.
    """
    business_leads_id = models.AutoField(primary_key=True)
    business_leads_name = models.CharField(max_length=255, null=True, blank=True)
    business_leads_address = models.CharField(max_length=500, null=True, blank=True)
    business_leads_phone_number = models.CharField(max_length=50, null=True, blank=True)
    business_leads_email = models.EmailField(max_length=255, null=True, blank=True)
    business_leads_website = models.URLField(max_length=500, null=True, blank=True)
    business_leads_rating = models.CharField(max_length=10, null=True, blank=True)
    business_leads_keyword = models.CharField(max_length=255, null=True, blank=True)
    business_leads_is_active = models.BooleanField(default=True)
    business_leads_is_deleted = models.BooleanField(default=False)
    business_leads_created_at = models.DateTimeField(auto_now_add=True)
    business_leads_updated_at = models.DateTimeField(auto_now=True)
 
    class Meta:
        db_table = "business_leads"
 
 
# 2. Scrape Job Tracking Model
class ScrapeJob(models.Model):
    """
    A schema to determine which keyword is searched/ and what are the jobs Example: Bulk Search or Individual Search
    """
    STATUS_CHOICES = [
        ('RUNNING', 'Running'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]
    scrape_jobs_id = models.AutoField(primary_key=True)
    scrape_jobs_unique_id = models.CharField(max_length=255, unique=True)
    scrape_jobs_query = models.TextField(null=True, blank=True)
    scrape_jobs_is_bulk = models.BooleanField(default=False)
    scrape_jobs_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='RUNNING')
    scrape_jobs_storage_size = models.BigIntegerField(default=0)
    scrape_jobs_is_active = models.BooleanField(default=True)
    scrape_jobs_is_deleted = models.BooleanField(default=False)
    scrape_jobs_created_at = models.DateTimeField(auto_now_add=True)
    scrape_jobs_updated_at = models.DateTimeField(null=True, blank=True)
 
    class Meta:
        db_table = "scrape_jobs"
 
 
# 3. Search History Model
class SearchHistory(models.Model):
    """
    This Schema is responsible to store data related to the search history. like the result count and storage size. 
    """

    search_history_id = models.AutoField(primary_key=True)
    search_history_query = models.CharField(max_length=500)
    search_history_keyword = models.CharField(max_length=255)
    search_history_result_count = models.IntegerField(default=0)
    search_history_storage_size = models.BigIntegerField(default=0)
    search_history_is_active = models.BooleanField(default=True)
    search_history_is_deleted = models.BooleanField(default=False)
    search_history_created_at = models.DateTimeField(auto_now_add=True)
    search_history_updated_at = models.DateTimeField(auto_now=True)
 
    class Meta:
        db_table = "search_history"