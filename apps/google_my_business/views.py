from rest_framework import generics
from apps.google_my_business.models import BusinessLead
from apps.google_my_business.serializers import BusinessLeadSerializer
import json 
import uuid
import pandas as pd
import csv
from django.http import JsonResponse
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import timedelta
from django.db.models import Q
from apps.google_my_business.services import scrape_gmb
from apps.google_my_business.tasks import start_gmb_scraping_task, start_bulk_gmb_scraping_task
from apps.google_my_business.models import BusinessLead, ScrapeJob, SearchHistory
from apps.google_my_business.serializers import BusinessLeadSerializer
from django.shortcuts import get_object_or_404

def scrape(request):
    return render(request, 'gmbscrape.html')

class BusinessLeadList(generics.ListAPIView):
    queryset = BusinessLead.objects.all()
    serializer_class = BusinessLeadSerializer

@csrf_exempt
def start_scrape_task(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            query = data.get('query')
            keyword = data.get('keyword', query)

            if not query:
                return JsonResponse({'status': 'error', 'message': 'Query cannot be empty.'}, status=400)

            # Check for existing job first (like GSE does)
            existing_job = ScrapeJob.objects.filter(
                scrape_jobs_query=query,
                scrape_jobs_is_bulk=False
            ).order_by('-scrape_jobs_created_at').first()

            if existing_job:
                print(f"Using existing GMB job {existing_job.scrape_jobs_unique_id} for query: '{query}'")
                
                # Find or create SearchHistory for this job
                search_history, created = SearchHistory.objects.get_or_create(
                    search_history_query=query,
                    search_history_keyword=keyword or query,
                    search_history_is_active=True,
                    search_history_is_deleted=False,
                    defaults={
                        'search_history_result_count': 0,
                        'search_history_storage_size': 0
                    }
                )
                if created:
                    print(f"Created new SearchHistory {search_history.search_history_id} for existing job")
                else:
                    print(f"Using existing SearchHistory {search_history.search_history_id}")
                
                # If job is stalled (PENDING/FAILED) or RUNNING but stale, re-queue it.
                should_requeue = existing_job.scrape_jobs_status in ['PENDING', 'FAILED']
                if existing_job.scrape_jobs_status == 'RUNNING':
                    last_touch = existing_job.scrape_jobs_updated_at or existing_job.scrape_jobs_created_at
                    # If no activity for 2 minutes, consider it stuck and requeue
                    if (timezone.now() - last_touch).total_seconds() > 120:
                        should_requeue = True
                        print(f"GMB job {existing_job.scrape_jobs_unique_id} looks stale; re-queueing.")

                if should_requeue:
                    existing_job.scrape_jobs_status = 'PENDING'
                    existing_job.save(update_fields=['scrape_jobs_status'])
                    try:
                        start_gmb_scraping_task.apply_async(args=[query, keyword, False], queue='gmb_tasks')
                        print(f"Re-queued GMB job {existing_job.scrape_jobs_unique_id} for query '{query}'")
                    except Exception as celery_error:
                        print(f"Celery not available, job will remain PENDING: {celery_error}")
                # RUNNING or COMPLETED: nothing to requeue; return current job info
                
                return JsonResponse({
                    'status': 'job_found',
                    'message': f"Using existing job for '{query}'",
                    'job_id': existing_job.scrape_jobs_unique_id,
                    'job_status': existing_job.scrape_jobs_status,
                    'search_history_id': search_history.search_history_id
                })
            else:
                # Create new job (like GSE does)
                job_unique_id = str(uuid.uuid4())
                job = ScrapeJob.objects.create(
                    scrape_jobs_unique_id=job_unique_id,
                    scrape_jobs_query=query,
                    scrape_jobs_is_bulk=False,
                    scrape_jobs_status='PENDING'
                )
                print(f"Created new GMB job {job_unique_id} for query: '{query}'")
                
                # Create SearchHistory record immediately for redirect
                search_history = SearchHistory.objects.create(
                    search_history_query=query,
                    search_history_keyword=keyword or query,
                    search_history_result_count=0,
                    search_history_storage_size=0,
                    search_history_is_active=True,
                    search_history_is_deleted=False
                )
                print(f"Created SearchHistory {search_history.search_history_id} for query: '{query}'")
                
                # Try to start processing with Celery
                try:
                    result = start_gmb_scraping_task.apply_async(args=[query, keyword, False], queue='gmb_tasks')
                    print(f"GMB Celery task queued: {result.id}")
                except Exception as celery_error:
                    print(f"Celery not available, job will remain PENDING: {celery_error}")
                    # Job stays PENDING, will be processed when Celery is available
                
                return JsonResponse({
                    'status': 'job_created',
                    'message': f"GMB job created for '{query}'",
                    'job_id': job_unique_id,
                    'job_status': 'PENDING',
                    'search_history_id': search_history.search_history_id
                })

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)

@csrf_exempt
def start_bulk_scrape_task(request):
    if request.method == 'POST':
        try:
            keywords_text = request.POST.get('keywords')
            file = request.FILES.get('file')
            keywords = []
            
            # Handle keywords from textarea
            if keywords_text:
                # Split by both comma and newline to handle different input formats
                keywords_from_text = []
                for line in keywords_text.split('\n'):
                    for keyword in line.split(','):
                        keywords_from_text.append(keyword.strip())
                keywords.extend(filter(None, keywords_from_text))
            
            # Handle file upload
            if file:
                file_extension = file.name.split('.')[-1].lower()
                
                # Read file
                if file_extension == 'csv':
                    df = pd.read_csv(file)
                elif file_extension in ['xlsx', 'xls']:
                    df = pd.read_excel(file)
                else:
                    return JsonResponse({'status': 'error', 'message': 'Unsupported file format. Use CSV or XLSX.'}, status=400)
                
                # Check for required columns
                if 'keyword' not in df.columns and 'query' not in df.columns:
                    return JsonResponse({'status': 'error', 'message': 'File must contain "keyword" or "query" column.'}, status=400)
                
                # Get keywords from file
                keywords_column = 'keyword' if 'keyword' in df.columns else 'query'
                file_keywords = df[keywords_column].dropna().unique().tolist()
                keywords.extend(file_keywords)
            
            # Ensure we have keywords from either source
            if not keywords:
                return JsonResponse({'status': 'error', 'message': 'No keywords provided. Please provide keywords or upload a file.'}, status=400)
            
            # Remove duplicates while preserving order
            keywords = list(dict.fromkeys(keywords))
            
            # Create bulk job in database first (like GSE does)
            bulk_job_id = str(uuid.uuid4())
            bulk_job = ScrapeJob.objects.create(
                scrape_jobs_unique_id=bulk_job_id,
                scrape_jobs_query=json.dumps({
                    'type': 'bulk',
                    'keywords': keywords,
                    'total_count': len(keywords),
                    'children': []
                }),
                scrape_jobs_is_bulk=True,
                scrape_jobs_status='PENDING'
            )
            
            # Create individual jobs for each keyword
            individual_job_ids = []
            children = []
            for keyword in keywords:
                if keyword and len(str(keyword).strip()) > 0:
                    individual_job_id = str(uuid.uuid4())
                    individual_job = ScrapeJob.objects.create(
                        scrape_jobs_unique_id=individual_job_id,
                        scrape_jobs_query=str(keyword).strip(),
                        scrape_jobs_is_bulk=True,
                        scrape_jobs_status='PENDING',
                        scrape_jobs_created_at=timezone.now()
                    )
                    individual_job_ids.append(individual_job_id)
                    children.append({'keyword': str(keyword).strip(), 'job_id': individual_job_id})
            
            # Update bulk job with children
            try:
                query_json = json.loads(bulk_job.scrape_jobs_query)
                if isinstance(query_json, dict):
                    query_json['children'] = children
                    query_json['type'] = query_json.get('type', 'bulk')
                    query_json['keywords'] = query_json.get('keywords', keywords)
                    query_json['total_count'] = query_json.get('total_count', len(keywords))
                    bulk_job.scrape_jobs_query = json.dumps(query_json)
                    bulk_job.save(update_fields=['scrape_jobs_query'])
            except Exception as e:
                print(f"Failed to persist children for bulk job {bulk_job_id}: {e}")
            
            # Try to start processing with Celery
            try:
                result = start_bulk_gmb_scraping_task.apply_async(args=[keywords, bulk_job.scrape_jobs_unique_id], queue='gmb_tasks')
                print(f"GMB Bulk Celery task queued: {result.id}")
            except Exception as celery_error:
                print(f"Celery not available, jobs will remain PENDING: {celery_error}")
                # Jobs stay PENDING, will be processed when Celery is available
            
            return JsonResponse({
                'status': 'bulk_jobs_created', 
                'message': f'Created {len(keywords)} GMB jobs',
                'bulk_job_id': bulk_job_id,
                'individual_job_ids': individual_job_ids,
                'keywords': keywords,
                'total_keywords': len(keywords),
                'search_type': 'bulk'
            })

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'File processing failed: {str(e)}'}, status=500)
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)

def get_job_status(request, job_id):
    try:
        job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
        
        # Check if all individual bulk jobs are completed
        if job.scrape_jobs_is_bulk:
            try:
                query_data = json.loads(job.scrape_jobs_query)
                if isinstance(query_data, dict) and query_data.get('type') == 'bulk':
                    # This is a bulk job - check individual jobs status
                    individual_jobs = ScrapeJob.objects.filter(
                        scrape_jobs_is_bulk=True,
                        scrape_jobs_created_at__gte=job.scrape_jobs_created_at
                    ).exclude(scrape_jobs_unique_id=job_id)
                    
                    completed_count = individual_jobs.filter(scrape_jobs_status='COMPLETED').count()
                    failed_count = individual_jobs.filter(scrape_jobs_status='FAILED').count()
                    total_count = individual_jobs.count()
                    
                    if total_count > 0 and (completed_count + failed_count) == total_count:
                        # All individual jobs completed
                        job.scrape_jobs_status = 'COMPLETED'
                        job.scrape_jobs_updated_at = timezone.now()
                        job.save()
                    
                    return JsonResponse({
                        'status': job.scrape_jobs_status,
                        'is_bulk': True,
                        'keywords': query_data.get('keywords', []),
                        'total_keywords': query_data.get('total_count', 0),
                        'completed_count': completed_count,
                        'failed_count': failed_count,
                        'storage_size': job.scrape_jobs_storage_size
                    })
            except:
                pass
            
            # Fallback for individual bulk jobs
            return JsonResponse({
                'status': job.scrape_jobs_status,
                'is_bulk': True,
                'query': job.scrape_jobs_query,
                'storage_size': job.scrape_jobs_storage_size
            })
        else:
            # Single search me job status automatically complete nahi karenge Sirf scraping process hi job ko complete karega
            query = job.scrape_jobs_query
            leads_count = 0
            
            if query:
                # Check if we have leads for this search
                leads_count = BusinessLead.objects.filter(
                    business_leads_keyword=query,
                    business_leads_is_active=True,
                    business_leads_is_deleted=False
                ).count()
            
            # Single job response - job status scraping process ke control me rahega
            return JsonResponse({
                'status': job.scrape_jobs_status,  # Direct database status return karo
                'is_bulk': False,
                'query': job.scrape_jobs_query,
                'storage_size': job.scrape_jobs_storage_size,
                'leads_count': leads_count
            })
            
    except ScrapeJob.DoesNotExist:
        return JsonResponse({'status': 'NOT_FOUND', 'message': 'Job not found.'}, status=404)

@csrf_exempt
def receive_lead_webhook(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            name = data.get('business_leads_name')
            address = data.get('business_leads_address')
            keyword = data.get('business_leads_keyword', 'Unknown')
            
            if not name or not address:
                return JsonResponse({'status': 'error', 'message': 'Missing name or address.'}, status=400)
            
            obj, created = BusinessLead.objects.update_or_create(
                business_leads_name=name,
                business_leads_address=address,
                defaults={
                    'business_leads_phone_number': data.get('business_leads_phone_number'), 
                    'business_leads_email': data.get('business_leads_email'),
                    'business_leads_website': data.get('business_leads_website'),
                    'business_leads_rating': data.get('business_leads_rating'),
                    'business_leads_keyword': keyword,
                }
            )
            
            # Job status update karo taki frontend polling data refresh kare
            try:
                job_id = data.get('job_id')
                if job_id:
                    job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
                    # Job update karo taki frontend polling refresh kare
                    job.scrape_jobs_updated_at = timezone.now()
                    job.save()
                    print(f"Webhook: Job {job_id} updated for frontend refresh")
            except Exception as e:
                print(f"Webhook job update error: {e}")
            
            return JsonResponse({'status': 'received'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'Processing failed: {str(e)}'}, status=500)
    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)

def get_leads_api(request):
# Return all leads data for the frontend to filter
    keyword_filter = request.GET.get('keyword', '')
    
    leads = BusinessLead.objects.filter(
        business_leads_is_active=True, 
        business_leads_is_deleted=False
    )
    
    if keyword_filter:
        leads = leads.filter(business_leads_keyword__icontains=keyword_filter)
    
    leads = leads.order_by('-business_leads_created_at')
    
    serializer = BusinessLeadSerializer(leads, many=True)
    return JsonResponse(serializer.data, safe=False)

def get_keywords_api(request):
    # Return all keywords for dropdown filter
    keywords = BusinessLead.objects.filter(
        business_leads_is_active=True,
        business_leads_is_deleted=False
    ).exclude(
        business_leads_keyword__isnull=True
    ).exclude(
        business_leads_keyword=''
    ).values_list('business_leads_keyword', flat=True).distinct().order_by('business_leads_keyword')
    
    return JsonResponse(list(keywords), safe=False)

# Get Search History
def get_search_history_api(request):
    try:
        def bulk_progress(job):
            """
            Calculate completed/failed child counts for a bulk job and return (completed, failed, total, keywords).
            Handles both 'bulk' and 'bulk_all_extractors' types.
            """
            try:
                qj = json.loads(job.scrape_jobs_query)
            except Exception:
                qj = {}
            
            job_type = qj.get('type') if isinstance(qj, dict) else None
            
            # Handle both 'bulk' and 'bulk_all_extractors' types
            if not (isinstance(qj, dict) and job_type in ['bulk', 'bulk_all_extractors']):
                return 0, 0, 0, []
            
            # Support both 'keywords' and 'queries' keys
            keywords = qj.get('keywords', []) or qj.get('queries', [])
            children = qj.get('children', [])
            completed = failed = 0
            total = len(children) if children else len(keywords)
            
            # If we have children array, use it
            if children:
                child_ids = [c.get('job_id') for c in children if c.get('job_id')]
                if child_ids:
                    child_jobs = ScrapeJob.objects.filter(scrape_jobs_unique_id__in=child_ids)
                    for cj in child_jobs:
                        if cj.scrape_jobs_status == 'COMPLETED':
                            completed += 1
                        elif cj.scrape_jobs_status == 'FAILED':
                            failed += 1
            else:
                # For 'bulk_all_extractors' without children, find child jobs by creation time
                if job_type == 'bulk_all_extractors' and keywords:
                    # Find individual jobs created around the same time with same bulk flag
                    child_jobs = ScrapeJob.objects.filter(
                        scrape_jobs_is_bulk=True,
                        scrape_jobs_created_at__gte=job.scrape_jobs_created_at,
                        scrape_jobs_created_at__lte=job.scrape_jobs_created_at + timedelta(minutes=5)
                    ).exclude(scrape_jobs_id=job.scrape_jobs_id)
                    
                    # Filter to only jobs that match the queries
                    matching_jobs = []
                    for cj in child_jobs:
                        if cj.scrape_jobs_query in keywords or cj.scrape_jobs_query.strip() in [k.strip() for k in keywords]:
                            matching_jobs.append(cj)
                    
                    total = len(matching_jobs) if matching_jobs else len(keywords)
                    for cj in matching_jobs:
                        if cj.scrape_jobs_status == 'COMPLETED':
                            completed += 1
                        elif cj.scrape_jobs_status == 'FAILED':
                            failed += 1
            
            return completed, failed, total, keywords

        completed_data = []
        running_data = []
        completed_queries = set()
        bulk_keywords_all = set()

        # --- Bulk jobs (parent) ---
        bulk_jobs = ScrapeJob.objects.filter(
            scrape_jobs_is_bulk=True,
            scrape_jobs_is_deleted=False
        ).order_by('-scrape_jobs_updated_at', '-scrape_jobs_created_at')

        for job in bulk_jobs:
            completed, failed, total, keywords = bulk_progress(job)
            total_count = total if total else len(keywords)
            
            # Skip bulk jobs with 0 keywords - don't display them in UI
            if total_count == 0 or len(keywords) == 0:
                continue
            
            # Determine desired status based on children
            desired_status = job.scrape_jobs_status
            if total_count > 0 and (completed + failed) == total_count:
                desired_status = 'FAILED' if failed > 0 else 'COMPLETED'
            elif job.scrape_jobs_status in [None, '']:
                desired_status = 'RUNNING'

            # Persist status correction if needed
            if desired_status != job.scrape_jobs_status:
                job.scrape_jobs_status = desired_status
                job.scrape_jobs_updated_at = timezone.now()
                job.save(update_fields=['scrape_jobs_status', 'scrape_jobs_updated_at'])

            for kw in keywords:
                bulk_keywords_all.add(str(kw))

            entry = {
                'id': job.scrape_jobs_id,
                'query': f"Bulk Search ({total_count} keywords)",
                'keywords': keywords,
                'status': desired_status,
                'result_count': 0,
                'storage_size': job.scrape_jobs_storage_size or 0,
                'created_at': job.scrape_jobs_updated_at or job.scrape_jobs_created_at,
                'is_bulk': True,
                'job_unique_id': job.scrape_jobs_unique_id
            }
            if desired_status == 'COMPLETED':
                completed_data.append(entry)
            else:
                running_data.append(entry)

        # --- Individual searches (SearchHistory) not part of a bulk ---
        individual_history = SearchHistory.objects.filter(
            search_history_is_active=True,
            search_history_is_deleted=False
        ).order_by('-search_history_updated_at')

        for item in individual_history:
            if item.search_history_keyword in bulk_keywords_all:
                continue
            corresponding_job = ScrapeJob.objects.filter(
                scrape_jobs_query=item.search_history_query,
                scrape_jobs_is_bulk=False
            ).order_by('-scrape_jobs_created_at').first()
            actual_status = 'COMPLETED'
            if corresponding_job:
                actual_status = corresponding_job.scrape_jobs_status

            completed_data.append({
                'id': item.search_history_id,
                'query': item.search_history_query,
                'keywords': [item.search_history_keyword],
                'status': actual_status,
                'result_count': item.search_history_result_count,
                'storage_size': item.search_history_storage_size,
                'created_at': item.search_history_updated_at,
                'is_bulk': False 
            })
            completed_queries.add(item.search_history_query)

        # --- Running individual jobs without history ---
        running_jobs = ScrapeJob.objects.filter(
            scrape_jobs_status__in=['RUNNING', 'PENDING']
        ).exclude(
            scrape_jobs_query__in=completed_queries
        ).exclude(
            scrape_jobs_is_bulk=True
        ).order_by('-scrape_jobs_created_at')

        for job in running_jobs:
            job_keywords = []
            query_display = job.scrape_jobs_query
            try:
                query_json = json.loads(job.scrape_jobs_query)
                if isinstance(query_json, dict) and query_json.get('type') == 'bulk' and 'keywords' in query_json:
                    job_keywords = query_json.get('keywords', [])
                    total_count = query_json.get('total_count', len(job_keywords))
                    query_display = f"Bulk Search ({total_count} keywords)"
                elif job.scrape_jobs_is_bulk:
                    continue
                else:
                    job_keywords = [job.scrape_jobs_query]
            except json.JSONDecodeError:
                if job.scrape_jobs_is_bulk:
                    continue
                job_keywords = [job.scrape_jobs_query]
            
            running_data.append({
                'id': job.scrape_jobs_id,
                'query': query_display,
                'keywords': job_keywords,
                'status': job.scrape_jobs_status,
                'result_count': 0,
                'storage_size': job.scrape_jobs_storage_size or 0,
                'created_at': job.scrape_jobs_created_at,
                'is_bulk': job.scrape_jobs_is_bulk,
                'job_unique_id': job.scrape_jobs_unique_id
            })

        combined_data = completed_data + running_data
        combined_data.sort(key=lambda x: x['created_at'], reverse=True)
        return JsonResponse(combined_data, safe=False)
        
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

# Bulk detail: per-keyword status for a bulk job
def get_bulk_detail_api(request, job_id):
    try:
        job = get_object_or_404(ScrapeJob, scrape_jobs_unique_id=job_id)
        # Ensure bulk job
        try:
            query_json = json.loads(job.scrape_jobs_query)
        except Exception:
            query_json = {}

        children = query_json.get('children', []) if isinstance(query_json, dict) else []

        details = []
        completed = 0
        failed = 0
        for child in children:
            keyword = child.get('keyword')
            child_id = child.get('job_id')
            status = 'UNKNOWN'
            search_history_id = None
            if child_id:
                try:
                    child_job = ScrapeJob.objects.get(scrape_jobs_unique_id=child_id)
                    status = child_job.scrape_jobs_status
                except ScrapeJob.DoesNotExist:
                    status = 'NOT_FOUND'
            # Try to find a SearchHistory record for this keyword
            try:
                sh = SearchHistory.objects.filter(
                    search_history_keyword=keyword,
                    search_history_is_active=True,
                    search_history_is_deleted=False
                ).order_by('-search_history_updated_at').first()
                if sh:
                    search_history_id = sh.search_history_id
            except Exception:
                pass
            if status == 'COMPLETED':
                completed += 1
            elif status == 'FAILED':
                failed += 1
            details.append({
                'keyword': keyword,
                'job_id': child_id,
                'status': status,
                'search_history_id': search_history_id
            })

        overall_status = job.scrape_jobs_status
        total = len(details)

        return JsonResponse({
            'job_id': job.scrape_jobs_unique_id,
            'status': overall_status,
            'total': total,
            'completed': completed,
            'failed': failed,
            'items': details
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

# Bulk export: CSV for all keywords in a bulk job
def bulk_export_csv_api(request, job_id):
    try:
        job = get_object_or_404(ScrapeJob, scrape_jobs_unique_id=job_id)
        try:
            query_json = json.loads(job.scrape_jobs_query)
        except Exception:
            query_json = {}
        if not isinstance(query_json, dict) or query_json.get('type') != 'bulk':
            return JsonResponse({'status': 'error', 'message': 'Not a bulk job'}, status=400)

        keywords = query_json.get('keywords', [])
        leads_qs = BusinessLead.objects.filter(
            business_leads_is_active=True,
            business_leads_is_deleted=False,
            business_leads_keyword__in=keywords
        ).order_by('-business_leads_created_at')

        # Build CSV
        headers = [
            'Name','Address','Phone Number','Email','Website','Rating','Keyword','Scraped At'
        ]
        def esc(val):
            if val is None:
                return ''
            return str(val).replace('"', '""')

        rows = [','.join(headers)]
        for lead in leads_qs:
            rows.append(','.join([
                f'"{esc(lead.business_leads_name)}"',
                f'"{esc(lead.business_leads_address)}"',
                f'"{esc(lead.business_leads_phone_number)}"',
                f'"{esc(lead.business_leads_email)}"',
                f'"{esc(lead.business_leads_website)}"',
                f'"{esc(lead.business_leads_rating)}"',
                f'"{esc(lead.business_leads_keyword)}"',
                f'"{esc(lead.business_leads_created_at)}"'
            ]))

        csv_content = '\n'.join(rows)
        response = HttpResponse(csv_content, content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="GMB_Bulk_{job_id}.csv"'
        return response
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

# Download Search History Data
def download_search_history_api(request, search_id):
    try:
        leads = None
        search_history = None
        scrape_job = None

        # Try to find as SearchHistory UUID
        try:
            search_history = SearchHistory.objects.get(search_history_id=search_id)
            leads = BusinessLead.objects.filter(
                business_leads_keyword=search_history.search_history_keyword,
                business_leads_is_active=True,
                business_leads_is_deleted=False
            ).order_by('-business_leads_created_at')
        except (SearchHistory.DoesNotExist, ValueError):
            # If not found or invalid UUID, try as ScrapeJob ID (integer)
            try:
                scrape_job = ScrapeJob.objects.get(pk=search_id)
                leads = BusinessLead.objects.filter(
                    business_leads_keyword=scrape_job.scrape_jobs_query,
                    business_leads_is_active=True,
                    business_leads_is_deleted=False
                ).order_by('-business_leads_created_at')
            except (ScrapeJob.DoesNotExist, ValueError):
                 return JsonResponse({'status': 'error', 'message': 'Search not found.'}, status=404)

        if leads is None:
             return JsonResponse({'status': 'error', 'message': 'No leads found for this search.'}, status=404)

        # If format=csv is requested, generate and return CSV file
        if request.GET.get('format') == 'csv':
            response = HttpResponse(content_type='text/csv; charset=utf-8')
            
            query_name = "export"
            if search_history:
                query_name = search_history.search_history_keyword
            elif scrape_job:
                query_name = scrape_job.scrape_jobs_query
            # Sanitize filename
            query_name = "".join(c for c in query_name if c.isalnum() or c in (' ', '_')).rstrip()
            
            response['Content-Disposition'] = f'attachment; filename="GMB_{query_name}_{search_id}.csv"'

            writer = csv.writer(response)
            writer.writerow(['Name', 'Address', 'Phone Number', 'Email', 'Website', 'Rating', 'Keyword', 'Scraped At'])
            
            for lead in leads:
                writer.writerow([
                    lead.business_leads_name,
                    lead.business_leads_address,
                    lead.business_leads_phone_number,
                    lead.business_leads_email,
                    lead.business_leads_website,
                    lead.business_leads_rating,
                    lead.business_leads_keyword,
                    lead.business_leads_created_at.strftime("%Y-%m-%d %H:%M:%S") if lead.business_leads_created_at else ""
                ])
            return response

        # Default to JSON response
        serializer = BusinessLeadSerializer(leads, many=True)
        return JsonResponse(serializer.data, safe=False)
        
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

# Delete Search History
@csrf_exempt
def delete_search_history_api(request, search_id):
    if request.method == 'DELETE':
        try:
            search_history = SearchHistory.objects.get(
                search_history_id=search_id,
                search_history_is_active=True,
                search_history_is_deleted=False
            )
            
            search_history.search_history_is_active = False
            search_history.search_history_is_deleted = True
            search_history.save()
            
            return JsonResponse({'status': 'success', 'message': 'Search history deleted successfully.'})
            
        except SearchHistory.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Search history not found.'}, status=404)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)

# View Functions for Rendering GMB Frontend Pages
def gmb_history_list_view(request):
    """
    Renders the main history page for the GMB Extractor.
    This page will list all past GMB search queries.
    """
    return render(request, 'google_my_business/gmb_history_list.html')


def gmb_history_detail_view(request, search_id):
    """
    Renders the detail page for a specific GMB search history item.
    Passes the search_id to the template for JavaScript to use.
    """
    return render(request, 'google_my_business/gmb_history_detail.html', {'search_id': search_id})