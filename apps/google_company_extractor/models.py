
from django.db import models
from django.utils import timezone

class BulkSearchJob(models.Model):
    bulk_search_job_created_at = models.DateTimeField(default=timezone.now)
    bulk_search_job_status = models.CharField(max_length=50, default="pending")

    class Meta:
        db_table = "bulk_search_job"
 

class CompanyQuery(models.Model):
    company_query_query_text = models.TextField(max_length=1024,null=True,blank=True)
    company_query_discovered_name = models.TextField(max_length=1024, blank=True, null=True)
    company_query_created_at = models.DateTimeField(default=timezone.now)
    company_query_status = models.CharField(max_length=50, default="pending")
    company_query_founder_name = models.TextField(max_length=1024, blank=True, null=True)
    company_query_founded_year = models.TextField(max_length=1024, blank=True, null=True)
    company_query_max_results = models.IntegerField(default=50) 
    company_query_bulk_job = models.ForeignKey(BulkSearchJob, on_delete=models.CASCADE, related_name="queries", null=True, blank=True)
    
    class Meta:
        db_table = "company_query"

class ExtractedSite(models.Model):
    extracted_site_company_query = models.ForeignKey(CompanyQuery, on_delete=models.CASCADE, related_name="sites",null=True, blank=True)
    extracted_site_url = models.URLField(max_length=1024)
    extracted_site_title = models.TextField(max_length=1024, blank=True, null=True)
    extracted_site_snippet = models.TextField(blank=True, null=True)
    extracted_site_fetched_at = models.DateTimeField(default=timezone.now)
    extracted_site_is_official = models.BooleanField(default=False)
    class Meta:
        db_table = "extracted_site"

class ContactInfo(models.Model):
    contact_info_site = models.ForeignKey(ExtractedSite, on_delete=models.CASCADE, related_name="contacts",null=True,blank=True)
    contact_info_emails = models.TextField(blank=True, null=True)
    contact_info_phones = models.TextField(blank=True, null=True)
    contact_info_addresses = models.TextField(blank=True, null=True)
    contact_info_social_links = models.TextField(blank=True, null=True)
    contact_info_registration_numbers = models.TextField(blank=True, null=True)
    contact_info_other_details = models.TextField(blank=True, null=True)

    def get_address_list(self):
        if self.contact_info_addresses and self.contact_info_addresses != 'No address available':
            return [addr.strip() for addr in self.contact_info_addresses.split('||') if addr.strip()]
        return []

    class Meta:
        db_table = "contact_info"