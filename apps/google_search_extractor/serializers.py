from rest_framework import serializers
from .models import SearchJob, ResultUrl, ContactInfo

class ContactInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactInfo
        fields = ['contactinfo_kind', 'contactinfo_value']


class ResultUrlSerializer(serializers.ModelSerializer):
    contacts = ContactInfoSerializer(many=True, read_only=True)

    class Meta:
        model = ResultUrl
        fields = [
            'resulturl_url', 
            'resulturl_title', 
            'resulturl_header',
            'resulturl_company_name',
            'contacts',
            'resulturl_page_number',
            'resulturl_rank_on_page'
        ]


class SearchJobDetailSerializer(serializers.ModelSerializer):
    urls = ResultUrlSerializer(many=True, read_only=True)

    class Meta:
        model = SearchJob
        fields = [
            'id', 
            'searchjob_batch_id',
            'searchjob_keyword', 
            'searchjob_status', 
            'searchjob_created_at',
            'searchjob_max_urls',
            'urls'
        ]


class SearchJobCreateSerializer(serializers.ModelSerializer):
    keyword = serializers.CharField(source='searchjob_keyword', max_length=255)
    max_urls = serializers.IntegerField(source='searchjob_max_urls', min_value=1, default=20)
    id = serializers.IntegerField(read_only=True)

    class Meta:
        model = SearchJob
        fields = ['id', 'keyword', 'max_urls']