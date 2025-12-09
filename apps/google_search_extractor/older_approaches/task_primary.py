from celery import shared_task
from django.db.models import F
from ..models import SearchJob, ResultUrl, ContactInfo
from .json_extractor_primary import google_search_scrape, fetch_html, extract_contacts
import time
import random

@shared_task
def process_search_job_batch(job_id, urls_to_fetch):
    """
    This is the worker task. It processes a SINGLE search job using ScraperAPI
    and saves the positional data for each URL.
    """
    job = None
    try:
        job = SearchJob.objects.get(id=job_id)
        if job.searchjob_status != 'pending':
            return f"Job {job_id} was not in 'pending' state. Skipping."

        job.searchjob_status = 'running'
        job.save()

        print(f"Job {job_id}: Starting Google Search for '{job.searchjob_keyword}'")
        
        results_from_engine = google_search_scrape(
            query=job.searchjob_keyword,
            num_results=urls_to_fetch
        )
        print(f"Job {job_id}: Google search returned {len(results_from_engine)} URLs with positions.")

        successful_scrapes = 0
        total_data_consumed = 0

        for result_info in results_from_engine:
            url = result_info['url']
            
            if ResultUrl.objects.filter(resulturl_job=job, resulturl_url=url).exists():
                continue

            time.sleep(random.uniform(1, 3))
            html = fetch_html(url)
            
            if html:
                data_kb = len(html.encode('utf-8')) / 1024.0
                total_data_consumed += data_kb
                data = extract_contacts(html, base_url=url)
                
                ru = ResultUrl.objects.create(
                    resulturl_job=job, 
                    resulturl_url=url,
                    resulturl_header=data.get('header', ''),
                    resulturl_page_number=result_info.get('page_number'),
                    resulturl_rank_on_page=result_info.get('rank_on_page')
                )
                
                for e in data.get('emails', []):
                    ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind='email', contactinfo_value=e)
                for p in data.get('phones', []):
                    ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind='phone', contactinfo_value=p)
                for a in data.get('addresses', []):
                    ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind='address', contactinfo_value=a)
                for k, vs in data.get('social', {}).items():
                    for v in vs:
                        ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind=f'social:{k}', contactinfo_value=v)
                
                successful_scrapes += 1
        
        job.searchjob_total_data_consumed_kb = F('searchjob_total_data_consumed_kb') + total_data_consumed
        job.searchjob_urls_fetched_count = job.urls.count()
        job.searchjob_status = 'done'
        job.save()
        
        return f"Job {job_id} completed. Scraped {successful_scrapes} new websites."

    except SearchJob.DoesNotExist:
        return f"Job {job_id} not found."
    except Exception as e:
        if job:
            job.searchjob_status = 'failed'
            job.save()
        job_id_for_message = job.id if job else job_id
        raise Exception(f"Job {job_id_for_message} failed: {str(e)}") from e


@shared_task
def fetch_more_results_task(job_id, results_to_add):
    """
    Task for the "Load More" feature, also handling positional data.
    """
    job = None
    try:
        job = SearchJob.objects.get(id=job_id)
        job.searchjob_status = 'fetching_more'
        job.save()

        existing_urls = set(ResultUrl.objects.filter(resulturl_job=job).values_list('resulturl_url', flat=True))
        
        total_results_to_fetch = len(existing_urls) + results_to_add
        
        all_results_from_engine = google_search_scrape(
            query=job.searchjob_keyword,
            num_results=total_results_to_fetch
        )
        
        new_results_to_process = [res for res in all_results_from_engine if res['url'] not in existing_urls]
        print(f"Job {job_id}: Found {len(new_results_to_process)} new URLs to scrape.")

        if not new_results_to_process:
            print(f"Job {job_id}: No new URLs found. Search may be exhausted.")
        
        successful_scrapes = 0
        total_data_consumed = 0
        for result_info in new_results_to_process:
            time.sleep(random.uniform(1, 3))
            html = fetch_html(result_info['url'])
            if html:
                data_kb = len(html.encode('utf-8')) / 1024.0
                total_data_consumed += data_kb

                data = extract_contacts(html, base_url=result_info['url'])

                ru = ResultUrl.objects.create(
                    resulturl_job=job,
                    resulturl_url=result_info['url'],
                    resulturl_header=data.get('header', ''),
                    resulturl_page_number=result_info.get('page_number'),
                    resulturl_rank_on_page=result_info.get('rank_on_page')
                )

                for e in data.get('emails', []): ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind='email', contactinfo_value=e)
                for p in data.get('phones', []): ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind='phone', contactinfo_value=p)
                for a in data.get('addresses', []): ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind='address', contactinfo_value=a)
                for k, vs in data.get('social', {}).items():
                    for v in vs: ContactInfo.objects.create(contactinfo_result=ru, contactinfo_kind=f'social:{k}', contactinfo_value=v)
                successful_scrapes += 1
        
        job.searchjob_total_data_consumed_kb = F('searchjob_total_data_consumed_kb') + total_data_consumed
        job.searchjob_urls_fetched_count = job.urls.count()
        job.searchjob_status = 'done'
        job.save()

        return f"Job {job_id} 'Load More' completed. Scraped {successful_scrapes} new websites."
    except Exception as e:
        if job: job.searchjob_status = 'failed'; job.save()
        raise Exception(f"Job {job_id} 'Load More' failed: {str(e)}") from e


@shared_task
def start_multiple_searches_task(job_ids, urls_to_fetch):
    """
    This 'manager' task used to loop through the keywords and create multiple tasks.
    """
    print(f"Manager task received {len(job_ids)} jobs to process.")
    for job_id in job_ids:
        process_search_job_batch.apply_async(
            args=[job_id, urls_to_fetch],
            countdown=random.uniform(5, 15)
        )
        print(f"Queued up worker task for Job ID: {job_id}")
    return f"Successfully queued {len(job_ids)} worker tasks."