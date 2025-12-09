from celery import shared_task
from django.db.models import F
from .models import SearchJob, ResultUrl, ContactInfo
from .json_extractor import google_search_scrape, fetch_html, extract_contacts, google_search_scrape_with_pagination, smart_fetch_html
import time
import random

@shared_task
def start_multiple_searches_task(job_ids, urls_to_fetch):
    """
    This 'manager' task starts multiple search jobs with delays
    """
    print(f"Manager task received {len(job_ids)} jobs to process.")
    for job_id in job_ids:
        process_search_job_batch.apply_async(
            args=[job_id, urls_to_fetch],
            countdown=random.uniform(5, 15)
        )
        print(f"Queued up worker task for Job ID: {job_id}")
    return f"Successfully queued {len(job_ids)} worker tasks."

@shared_task
def process_search_job_batch(job_id, urls_to_fetch):
    """
    Check existing results first, use existing data, fetch only new URLs
    """
    job = None
    try:
        job = SearchJob.objects.get(id=job_id)
        
        # If job is already done, don't process again
        if job.searchjob_status == 'done':
            print(f"Job {job_id} is already done. Skipping processing.")
            return f"Job {job_id} already completed."

        job.searchjob_status = 'running'
        job.save()

        print(f"Job {job_id}: Processing keyword '{job.searchjob_keyword}'")
        
        # --- Get existing URLs for this keyword across ALL jobs ---
        existing_urls = set(ResultUrl.objects.filter(
            resulturl_job__searchjob_keyword=job.searchjob_keyword
        ).values_list('resulturl_url', flat=True))
        
        print(f"Job {job_id}: Found {len(existing_urls)} existing URLs for this keyword")
        
        # --- existing results to this job if they don't exist ---
        existing_results_for_keyword = ResultUrl.objects.filter(
            resulturl_job__searchjob_keyword=job.searchjob_keyword
        ).exclude(resulturl_job=job)  # Exclude current job's results
        
        copied_count = 0
        for existing_result in existing_results_for_keyword:
            # Check if this URL already exists in current job
            if not ResultUrl.objects.filter(resulturl_job=job, resulturl_url=existing_result.resulturl_url).exists():
                # Create a copy for this job
                new_ru = ResultUrl.objects.create(
                    resulturl_job=job,
                    resulturl_url=existing_result.resulturl_url,
                    resulturl_header=existing_result.resulturl_header,
                    resulturl_company_name=existing_result.resulturl_company_name,
                    resulturl_page_number=existing_result.resulturl_page_number,
                    resulturl_rank_on_page=existing_result.resulturl_rank_on_page
                )
                # Copy contact info
                for contact in existing_result.contacts.all():
                    ContactInfo.objects.create(
                        contactinfo_result=new_ru,
                        contactinfo_kind=contact.contactinfo_kind,
                        contactinfo_value=contact.contactinfo_value
                    )
                copied_count += 1
        
        print(f"Job {job_id}: Copied {copied_count} existing results to current job")
        
        # Check if we already have enough results
        current_urls_count = job.urls.count()
        if current_urls_count >= urls_to_fetch:
            print(f"Job {job_id}: Already have {current_urls_count} results. Marking as done.")
            job.searchjob_urls_fetched_count = current_urls_count
            job.searchjob_status = 'done'
            job.save()
            return f"Job {job_id} completed using existing data. URLs: {current_urls_count}"
        
        # --- Fetch only NEW results if needed ---
        results_needed = urls_to_fetch - current_urls_count
        print(f"Job {job_id}: Need {results_needed} more results")
        
        if results_needed > 0:
            results_from_engine = google_search_scrape_with_pagination(
                query=job.searchjob_keyword,
                num_results=results_needed,
                existing_urls=existing_urls
            )
            print(f"Job {job_id}: Google search returned {len(results_from_engine)} new URLs")
            
            successful_scrapes = 0
            total_data_consumed = 0
            
            for result_info in results_from_engine:
                url = result_info['url']
                
                # Double check if URL already exists
                if ResultUrl.objects.filter(resulturl_job=job, resulturl_url=url).exists():
                    continue
                
                if url in existing_urls:
                    continue
                
                time.sleep(random.uniform(1, 3))
                html, used_scraper_api = smart_fetch_html(url)
                
                if html:
                    data_kb = len(html.encode('utf-8')) / 1024.0
                    total_data_consumed += data_kb
                    data = extract_contacts(html, base_url=url)
                    
                    # Log API usage for monitoring
                    if used_scraper_api:
                        print(f"Used Scraper API for {url}")
                    else:
                        print(f"Used Selenium for {url} (saved API credits)")
                    
                    ru = ResultUrl.objects.create(
                        resulturl_job=job, 
                        resulturl_url=url,
                        resulturl_header=data.get('header', ''),
                        resulturl_company_name=data.get('company_name', ''),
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
            print(f"Job {job_id}: Successfully scraped {successful_scrapes} new websites")
        else:
            print(f"Job {job_id}: No new scraping needed")
        
        # Update final counts and status
        job.searchjob_urls_fetched_count = job.urls.count()
        job.searchjob_status = 'done'
        job.save()
        
        return f"Job {job_id} completed. Total URLs: {job.searchjob_urls_fetched_count}"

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
    Check existing data before fetching more
    """
    job = None
    try:
        job = SearchJob.objects.get(id=job_id)
        job.searchjob_status = 'fetching_more'
        job.save()

        # Get existing URLs for this keyword across all jobs
        existing_urls = set(ResultUrl.objects.filter(
            resulturl_job__searchjob_keyword=job.searchjob_keyword
        ).values_list('resulturl_url', flat=True))
        
        print(f"Job {job_id}: Found {len(existing_urls)} existing URLs for keyword '{job.searchjob_keyword}'")
        
        total_results_to_fetch = job.searchjob_urls_fetched_count + results_to_add
        
        all_results_from_engine = google_search_scrape_with_pagination(
            query=job.searchjob_keyword,
            num_results=total_results_to_fetch,
            existing_urls=existing_urls
        )
        
        new_results_to_process = [res for res in all_results_from_engine if res['url'] not in existing_urls]
        print(f"Job {job_id}: Found {len(new_results_to_process)} new URLs to scrape.")

        if not new_results_to_process:
            print(f"Job {job_id}: No new URLs found. Search may be exhausted.")
            job.searchjob_status = 'done'
            job.save()
            return f"Job {job_id}: No new URLs found for 'Load More'."
        
        successful_scrapes = 0
        total_data_consumed = 0
        for result_info in new_results_to_process:
            time.sleep(random.uniform(1, 3))
            html, used_scraper_api = smart_fetch_html(result_info['url'])
            if html:
                data_kb = len(html.encode('utf-8')) / 1024.0
                total_data_consumed += data_kb

                data = extract_contacts(html, base_url=result_info['url'])
                
                # Log API usage for monitoring
                if used_scraper_api:
                    print(f"Used Scraper API for {result_info['url']}")
                else:
                    print(f"Used Selenium for {result_info['url']} (saved API credits)")

                ru = ResultUrl.objects.create(
                    resulturl_job=job,
                    resulturl_url=result_info['url'],
                    resulturl_header=data.get('header', ''),
                    resulturl_company_name=data.get('company_name', ''),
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

        return f"Job {job_id} 'Load More' completed. Scraped {successful_scrapes} new websites."
    except Exception as e:
        if job: 
            job.searchjob_status = 'failed'
            job.save()
        raise Exception(f"Job {job_id} 'Load More' failed: {str(e)}") from e