from django.db import models

class BusinessLead(models.Model):
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=500, null=True, blank=True)
    phone_number = models.CharField(max_length=50, null=True, blank=True)
    website = models.URLField(max_length=500, null=True, blank=True)
    rating = models.CharField(max_length=10, null=True, blank=True)
    reviews = models.TextField(null=True, blank=True)
    scraped_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "leads_businesslead"

