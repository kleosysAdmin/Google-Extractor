from rest_framework import serializers
from apps.google_my_business.models import BusinessLead, ScrapeJob

class BusinessLeadSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessLead
        fields = [
            'business_leads_id',
            'business_leads_name',
            'business_leads_address', 
            'business_leads_phone_number',
            'business_leads_email',
            'business_leads_website',
            'business_leads_rating',
            'business_leads_keyword',
            'business_leads_created_at'
        ]

class ScrapeJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScrapeJob
        fields = '__all__'