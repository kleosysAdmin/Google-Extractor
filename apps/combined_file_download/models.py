import uuid
from django.db import models
from django.utils import timezone

class CombinedSearchJob(models.Model):
    STATUS_CHOICES = [
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    combined_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running')
    
    # Foreign keys - CORRECTED FIELDS
    search_extractor_batch = models.ForeignKey(
        'google_search_extractor.SearchJob', 
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
    
    gmb_extractor_batch = models.ForeignKey(
        'google_my_business.ScrapeJob',
        on_delete=models.CASCADE, 
        null=True,
        blank=True
    )
    
    company_extractor_batch = models.ForeignKey(
        'google_company_extractor.BulkSearchJob',
        on_delete=models.CASCADE,
        null=True, 
        blank=True
    )
    
    class Meta:
        db_table = "combined_search_jobs"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Combined Search {self.combined_id} - {self.status}"

    def is_gmb_bulk_completed(self):
        """Check if GMB bulk job is completed - SIMPLIFIED"""
        if not self.gmb_extractor_batch:
            return False
            
        # Directly check the bulk job status
        return self.gmb_extractor_batch.scrape_jobs_status in ['COMPLETED', 'completed', 'done']
    
    def is_completed(self):
        """Check if all three extractors have completed"""
        if self.status.lower() == 'completed':
            return True

        search_done = (not self.search_extractor_batch) or \
                      (self.search_extractor_batch.searchjob_status.lower() in ['completed', 'done'])

        gmb_done = (not self.gmb_extractor_batch) or \
                   (self.gmb_extractor_batch.scrape_jobs_status.lower() in ['completed', 'done'])

        company_done = (not self.company_extractor_batch) or \
                       (self.company_extractor_batch.bulk_search_job_status.lower() in ['completed', 'done'])

        if search_done and gmb_done and company_done:
            if self.search_extractor_batch or self.gmb_extractor_batch or self.company_extractor_batch:
                return True
        return False

    def update_status(self):
        """Update combined status based on individual extractor statuses"""
        if self.status.lower() == 'completed':
            return

        # Check for failure first
        search_failed = self.search_extractor_batch and self.search_extractor_batch.searchjob_status.lower() == 'failed'
        gmb_failed = self.gmb_extractor_batch and self.gmb_extractor_batch.scrape_jobs_status.lower() == 'failed'
        company_failed = self.company_extractor_batch and self.company_extractor_batch.bulk_search_job_status.lower() == 'failed'

        if search_failed or gmb_failed or company_failed:
            self.status = 'failed'
        # Then check for completion
        elif self.is_completed():
            self.status = 'completed'
        # Otherwise, it's still running
        else:
            self.status = 'running'
        
        self.save()
        return False