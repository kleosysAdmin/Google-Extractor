
from django.db import models
from django.utils import timezone

class CompanyQuery(models.Model):
    query_text = models.CharField(max_length=512)
    created_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=50, default="pending")
    founder_name = models.CharField(max_length=512, blank=True, null=True)
    founded_year = models.CharField(max_length=50, blank=True, null=True)
    revenue = models.CharField(max_length=256, blank=True, null=True)

    def __str__(self):
        return f"{self.query_text} ({self.id})"


class ExtractedSite(models.Model):
    company_query = models.ForeignKey(CompanyQuery, on_delete=models.CASCADE, related_name="sites")
    url = models.URLField()
    title = models.CharField(max_length=1024, blank=True, null=True)
    snippet = models.TextField(blank=True, null=True)
    fetched_at = models.DateTimeField(default=timezone.now)
    is_official = models.BooleanField(default=False)

    def __str__(self):
        official_status = "[OFFICIAL] " if self.is_official else ""
        return f"{official_status}{self.title or self.url}"


class ContactInfo(models.Model):
    site = models.ForeignKey(ExtractedSite, on_delete=models.CASCADE, related_name="contacts")
    emails = models.TextField(blank=True, null=True)  
    phones = models.TextField(blank=True, null=True)
    addresses = models.TextField(blank=True, null=True)
    social_links = models.TextField(blank=True, null=True)
    registration_numbers = models.TextField(blank=True, null=True)
    raw_html_snapshot = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Contacts for {self.site.url}"