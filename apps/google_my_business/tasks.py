from celery import shared_task
from django.db.models import F
from .models import ScrapeJob, SearchHistory, BusinessLead
from .services import scrape_gmb
import time
import random
import uuid
import json
from django.utils import timezone

@shared_task
def start_gmb_scraping_task(query, keyword=None, is_bulk=False, bulk_query=None):
    """
    Main task to start GMB scraping job
    """
    try:
        # Find existing PENDING job for this query
        job = ScrapeJob.objects.filter(
            scrape_jobs_query=query,
            scrape_jobs_is_bulk=is_bulk,
            scrape_jobs_status='PENDING'
        ).order_by('-scrape_jobs_created_at').first()
        
        if not job:
            # Create new job if not found
            job_id = str(uuid.uuid4())
            job = ScrapeJob.objects.create(
                scrape_jobs_unique_id=job_id,
                scrape_jobs_query=query,
                scrape_jobs_is_bulk=is_bulk,
                scrape_jobs_status='PENDING'
            )
            print(f"GMB Job {job_id}: Created new job for query: '{query}'")
        else:
            print(f"GMB Job {job.scrape_jobs_unique_id}: Found existing PENDING job for query: '{query}'")
        
        # Update job status to RUNNING
        job.scrape_jobs_status = 'RUNNING'
        job.save()
        
        print(f"GMB Job {job.scrape_jobs_unique_id}: Starting scraping for query: '{query}'")
        
        # Start the actual scraping process
        process_gmb_scraping_task.apply_async(
            args=[job.scrape_jobs_unique_id, query, keyword],
            countdown=random.uniform(2, 5),  # Small delay to avoid conflicts
            queue='gmb_tasks'
        )
        
        return f"GMB Job {job.scrape_jobs_unique_id} queued successfully for query: '{query}'"
        
    except Exception as e:
        print(f"Error processing GMB job for query '{query}': {e}")
        raise Exception(f"Failed to process GMB job: {str(e)}") from e

@shared_task
def process_gmb_scraping_task(job_id, query, keyword=None):
    """
    Process the actual GMB scraping
    """
    job = None
    try:
        job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
        
        # Check if job is already completed or failed
        if job.scrape_jobs_status in ['COMPLETED', 'FAILED']:
            print(f"GMB Job {job_id} is already {job.scrape_jobs_status}. Skipping.")
            return f"GMB Job {job_id} already processed."
        
        # Update status to running
        job.scrape_jobs_status = 'RUNNING'
        job.save()
        
        print(f"GMB Job {job_id}: Processing query '{query}' with keyword '{keyword or query}'")
        
        # Call the scraping function
        scrape_gmb(query, job_id, keyword)
        
        # The scrape_gmb function will update the job status
        # But let's double-check and update if needed
        job.refresh_from_db()
        if job.scrape_jobs_status == 'RUNNING':
            job.scrape_jobs_status = 'COMPLETED'
            job.scrape_jobs_updated_at = timezone.now()
            job.save()
            print(f"GMB Job {job_id} marked as COMPLETED")
        
        return f"GMB Job {job_id} completed successfully"
        
    except ScrapeJob.DoesNotExist:
        return f"GMB Job {job_id} not found."
    except Exception as e:
        if job:
            job.scrape_jobs_status = 'FAILED'
            job.scrape_jobs_updated_at = timezone.now()
            job.save()
        print(f"GMB Job {job_id} failed: {str(e)}")
        raise Exception(f"GMB Job {job_id} failed: {str(e)}") from e

@shared_task
def start_bulk_gmb_scraping_task(queries_list, bulk_job_id=None, bulk_query_name="bulk_gmb_extraction"):
    """
    Start multiple GMB scraping jobs for bulk processing.
    If bulk_job_id is provided, reuse the existing bulk job instead of creating a new one.
    """
    try:
        bulk_job = None

        if bulk_job_id:
            try:
                bulk_job = ScrapeJob.objects.get(scrape_jobs_unique_id=bulk_job_id, scrape_jobs_is_bulk=True)
            except ScrapeJob.DoesNotExist:
                bulk_job = None

        if not bulk_job:
            # Fallback to legacy lookup by name (kept for compatibility)
            bulk_job = ScrapeJob.objects.filter(
                scrape_jobs_query__contains=bulk_query_name,
                scrape_jobs_is_bulk=True,
                scrape_jobs_status='PENDING'
            ).order_by('-scrape_jobs_created_at').first()

        if not bulk_job:
            # Create new bulk job if not found (only when caller did not create one)
            bulk_job_uuid = str(uuid.uuid4())
            bulk_job = ScrapeJob.objects.create(
                scrape_jobs_unique_id=bulk_job_uuid,
                scrape_jobs_query=json.dumps({
                    'type': 'bulk',
                    'keywords': queries_list,
                    'total_count': len(queries_list),
                    'children': []
                }),
                scrape_jobs_is_bulk=True,
                scrape_jobs_status='PENDING'
            )
            print(f"GMB Bulk Job {bulk_job_uuid}: Created new bulk job for {len(queries_list)} queries")
        else:
            print(f"GMB Bulk Job {bulk_job.scrape_jobs_unique_id}: Reusing existing bulk job for {len(queries_list)} queries")
        
        # Update bulk job status to RUNNING
        bulk_job.scrape_jobs_status = 'RUNNING'
        bulk_job.save()
        
        print(f"GMB Bulk Job {bulk_job.scrape_jobs_unique_id}: Starting {len(queries_list)} individual jobs")
        
        # Start individual jobs with delays
        for i, query in enumerate(queries_list):
            start_gmb_scraping_task.apply_async(
                args=[query, query, True, bulk_query_name],
                countdown=random.uniform(5 + i*2, 10 + i*2),  # Staggered delays
                queue='gmb_tasks'
            )
            print(f"GMB Bulk Job {bulk_job.scrape_jobs_unique_id}: Queued individual job {i+1}/{len(queries_list)} for '{query}'")
        
        return f"GMB Bulk Job {bulk_job.scrape_jobs_unique_id}: Successfully queued {len(queries_list)} individual jobs"
        
    except Exception as e:
        print(f"Error processing GMB bulk job: {e}")
        raise Exception(f"Failed to process GMB bulk job: {str(e)}") from e

@shared_task
def cleanup_old_gmb_jobs_task(days_old=7):
    """
    Clean up old completed GMB jobs and their data
    """
    try:
        from datetime import timedelta
        cutoff_date = timezone.now() - timedelta(days=days_old)
        
        # Find old completed jobs
        old_jobs = ScrapeJob.objects.filter(
            scrape_jobs_status='COMPLETED',
            scrape_jobs_created_at__lt=cutoff_date,
            scrape_jobs_is_deleted=False
        )
        
        deleted_count = 0
        for job in old_jobs:
            # Soft delete the job
            job.scrape_jobs_is_deleted = True
            job.scrape_jobs_updated_at = timezone.now()
            job.save()
            
            # Delete associated business leads
            BusinessLead.objects.filter(
                business_leads_keyword__icontains=job.scrape_jobs_query
            ).update(
                business_leads_is_deleted=True,
                business_leads_updated_at=timezone.now()
            )
            
            deleted_count += 1
        
        print(f"GMB Cleanup: Soft deleted {deleted_count} old jobs and their data")
        return f"GMB Cleanup: Processed {deleted_count} old jobs"
        
    except Exception as e:
        print(f"Error in GMB cleanup task: {e}")
        raise Exception(f"GMB cleanup failed: {str(e)}") from e

@shared_task
def update_gmb_job_status_task(job_id, status, result_count=None, storage_size=None):
    """
    Update GMB job status and statistics
    """
    try:
        job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
        
        job.scrape_jobs_status = status
        job.scrape_jobs_updated_at = timezone.now()
        
        if result_count is not None:
            # Update storage size if provided
            if storage_size is not None:
                job.scrape_jobs_storage_size = storage_size
        
        job.save()
        
        print(f"GMB Job {job_id}: Status updated to {status}")
        return f"GMB Job {job_id} status updated to {status}"
        
    except ScrapeJob.DoesNotExist:
        return f"GMB Job {job_id} not found for status update"
    except Exception as e:
        print(f"Error updating GMB job {job_id} status: {e}")
        raise Exception(f"Failed to update GMB job status: {str(e)}") from e
