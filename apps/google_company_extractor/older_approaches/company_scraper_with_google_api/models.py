# models.py
from django.db import models

class Company(models.Model):
    name = models.CharField(max_length=255)
    search_keyword = models.CharField(max_length=255)
    official_website = models.URLField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name

class CompanyData(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    
    # Basic Information
    emails = models.JSONField(default=list)
    phone_numbers = models.JSONField(default=list)
    addresses = models.JSONField(default=list)
    
    # Company Registration Details
    cin_number = models.CharField(max_length=100, blank=True, null=True)
    registration_number = models.CharField(max_length=100, blank=True, null=True)
    
    # Company Details
    founders = models.JSONField(default=list)
    founded_year = models.IntegerField(null=True, blank=True)
    industry_type = models.CharField(max_length=255, blank=True, null=True)
    company_type = models.CharField(max_length=255, blank=True, null=True)
    
    # Social Media Links
    social_media_links = models.JSONField(default=dict)
    
    # Additional Data
    company_websites = models.JSONField(default=list)  # All found websites
    extracted_urls = models.JSONField(default=list)    # URLs where data was extracted from
    
    # Raw extracted data
    raw_data = models.JSONField(default=dict)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Data for {self.company.name}"