import uuid
from django.db import models


class SearchJob(models.Model):
    searchjob_batch_id = models.UUIDField(default=uuid.uuid4, editable=False)
    searchjob_keyword = models.CharField(max_length=255)
    searchjob_created_at = models.DateTimeField(auto_now_add=True)
    searchjob_status = models.CharField(max_length=20, default='pending')
    searchjob_max_urls = models.IntegerField(default=20)
    searchjob_total_data_consumed_kb = models.IntegerField(default=0)
    searchjob_urls_fetched_count = models.IntegerField(default=0)


    class Meta:
        db_table = 'extractor_app_searchjob'
        indexes = [
            models.Index(fields=['searchjob_keyword', 'searchjob_status']),
            models.Index(fields=['searchjob_keyword']),
        ]

    def __str__(self):
        return f"{self.searchjob_keyword} ({self.id})"


class ResultUrl(models.Model):
    resulturl_job = models.ForeignKey(SearchJob, on_delete=models.CASCADE, related_name='urls')
    resulturl_url = models.TextField()
    resulturl_title = models.TextField(blank=True, null=True)
    resulturl_header = models.TextField(blank=True, null=True)
    resulturl_company_name = models.TextField(blank=True, null=True)
    resulturl_page_number = models.IntegerField(null=True, blank=True)
    resulturl_rank_on_page = models.IntegerField(null=True, blank=True)
    resulturl_fetched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'extractor_app_resulturl'
        indexes = [
            models.Index(fields=['resulturl_job', 'resulturl_url']),
            models.Index(fields=['resulturl_url']),
        ]

    def __str__(self):
        return self.resulturl_url


class ContactInfo(models.Model):
    contactinfo_result = models.ForeignKey(ResultUrl, on_delete=models.CASCADE, related_name='contacts')
    contactinfo_kind = models.CharField(max_length=50) # 'email','phone','social'
    contactinfo_value = models.TextField()

    class Meta:
        db_table = 'extractor_app_contactinfo'

    def __str__(self):
        return f"{self.contactinfo_kind}: {self.contactinfo_value[:60]}"