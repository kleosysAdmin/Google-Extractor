from rest_framework import serializers
from apps.google_company_extractor.models import CompanyQuery, BulkSearchJob, ExtractedSite, ContactInfo
import json

class ContactInfoSerializer(serializers.ModelSerializer):
    """
    Serializer for the ContactInfo model.
    """
    class Meta:
        model = ContactInfo
        fields = ['contact_info_emails', 'contact_info_phones', 'contact_info_addresses', 'contact_info_social_links', 'contact_info_registration_numbers']

class ExtractedSiteSerializer(serializers.ModelSerializer):
    """
    Serializer for the ExtractedSite model, including nested contact information.
    """
    contacts = ContactInfoSerializer(many=True, read_only=True)

    class Meta:
        model = ExtractedSite
        fields = ['extracted_site_url', 'extracted_site_title', 'extracted_site_is_official', 'contacts']

class CompanyQuerySerializer(serializers.ModelSerializer):
    """
    Serializer for the CompanyQuery model, which is the main object for a single search.
    It includes nested results from all sites found.
    """
    sites = ExtractedSiteSerializer(many=True, read_only=True)

    class Meta:
        model = CompanyQuery
        fields = [
            'id', 'company_query_query_text', 'company_query_discovered_name', 'company_query_status', 'company_query_founder_name',
            'company_query_founded_year', 'company_query_created_at', 'sites'
        ]

class BulkSearchJobSerializer(serializers.ModelSerializer):
    """
    Serializer for the BulkSearchJob model.
    It includes all associated company queries and a calculated progress percentage.
    """
    queries = CompanyQuerySerializer(many=True, read_only=True)
    progress = serializers.SerializerMethodField()

    class Meta:
        model = BulkSearchJob
        fields = ['id', 'bulk_search_job_status', 'bulk_search_job_created_at', 'progress', 'queries']

    def get_progress(self, obj):
        """
        Calculates the completion percentage of the bulk job.
        """
        total = obj.queries.count()
        if total == 0:
            return 0
        completed = obj.queries.exclude(company_query_status__in=['pending', 'running']).count()
        return int((completed / total) * 100)