import json 
import threading
import uuid
import pandas as pd
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.db.models import Q
from .services import scrape_gmb
from apps.leads.models import BusinessLead, ScrapeJob, SearchHistory
from apps.leads.serializers import BusinessLeadSerializer

def scrape(request):
    return render(request, 'scraper/gmbscrape.html')

@csrf_exempt
def start_scrape_task(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body) 
            query = data.get('query')
            keyword = data.get('keyword', query)

            if not query:
                return JsonResponse({'status': 'error', 'message': 'Query cannot be empty.'}, status=400)
            
            # SMART CACHE Check for similar searches in history
            similar_searches = SearchHistory.objects.filter(
                Q(search_history_query__icontains=query) | 
                Q(search_history_keyword__icontains=keyword),
                search_history_is_active=True,
                search_history_is_deleted=False,
                search_history_result_count__gt=0
            ).order_by('-search_history_created_at')
            
            cached_data = []
            cached_storage = 0
            cached_count = 0
            
            if similar_searches.exists():
                # Get the most relevant similar search
                best_match = similar_searches.first()
                cached_keyword = best_match.search_history_keyword
                
                # Get cached data from database
                cached_leads = BusinessLead.objects.filter(
                    business_leads_keyword=cached_keyword,
                    business_leads_is_active=True,
                    business_leads_is_deleted=False
                ).order_by('-business_leads_created_at')
                
                serializer = BusinessLeadSerializer(cached_leads, many=True)
                cached_data = serializer.data
                cached_storage = best_match.search_history_storage_size
                cached_count = best_match.search_history_result_count
                
                # Return cached data immediately and start background scraping
                job_unique_id = str(uuid.uuid4())
                job = ScrapeJob.objects.create(
                    scrape_jobs_unique_id=job_unique_id,
                    scrape_jobs_query=query,
                    scrape_jobs_is_bulk=False,
                    scrape_jobs_status='RUNNING'
                )
                
                # Start scraper in background
                thread = threading.Thread(target=scrape_gmb, args=(query, job_unique_id, keyword))
                thread.daemon = True
                thread.start()

                return JsonResponse({
                    'status': 'from_cache_with_background', 
                    'message': f"Showing cached data for similar search '{best_match.search_history_query}'. New scraping started in background.",
                    'data': cached_data,
                    'result_count': cached_count,
                    'storage_size': cached_storage,
                    'job_id': job_unique_id,
                    'cached_from': best_match.search_history_query,
                    'search_type': 'single'
                })
            
            # Create main job if no cache found
            job_unique_id = str(uuid.uuid4())
            job = ScrapeJob.objects.create(
                scrape_jobs_unique_id=job_unique_id,
                scrape_jobs_query=query,
                scrape_jobs_is_bulk=False,
                scrape_jobs_status='RUNNING'
            )
            
            # Start scraper
            thread = threading.Thread(target=scrape_gmb, args=(query, job_unique_id, keyword))
            thread.daemon = True
            thread.start()

            return JsonResponse({
                'status': 'job_started', 
                'message': f"Scraping job for '{query}' started.",
                'job_id': job_unique_id,
                'search_type': 'single'
            })

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)

@csrf_exempt
def start_bulk_scrape_task(request):
    if request.method == 'POST':
        try:
            if 'file' not in request.FILES:
                return JsonResponse({'status': 'error', 'message': 'No file uploaded.'}, status=400)
            
            file = request.FILES['file']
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
            
            # Get keywords
            keywords_column = 'keyword' if 'keyword' in df.columns else 'query'
            keywords = df[keywords_column].dropna().unique().tolist()
            
            if not keywords:
                return JsonResponse({'status': 'error', 'message': 'No valid keywords found in the file.'}, status=400)
            
            # Create main bulk job record
            bulk_job_id = str(uuid.uuid4())
            bulk_job = ScrapeJob.objects.create(
                scrape_jobs_unique_id=bulk_job_id,
                scrape_jobs_query=json.dumps({
                    'type': 'bulk',
                    'keywords': keywords,
                    'total_count': len(keywords)
                }),
                scrape_jobs_is_bulk=True,
                scrape_jobs_status='RUNNING'
            )
            
            # Start individual jobs for each keyword
            individual_job_ids = []
            for keyword in keywords:
                if keyword and len(str(keyword).strip()) > 0:
                    individual_job_id = str(uuid.uuid4())
                    individual_job = ScrapeJob.objects.create(
                        scrape_jobs_unique_id=individual_job_id,
                        scrape_jobs_query=str(keyword).strip(),
                        scrape_jobs_is_bulk=True,
                        scrape_jobs_status='RUNNING',
                        scrape_jobs_created_at=timezone.now()
                    )
                    
                    # Start scraping thread
                    thread = threading.Thread(
                        target=scrape_gmb, 
                        args=(str(keyword).strip(), individual_job_id, str(keyword).strip())
                    )
                    thread.daemon = True
                    thread.start()
                    
                    individual_job_ids.append(individual_job_id)
            
            return JsonResponse({
                'status': 'bulk_jobs_started', 
                'message': f'Started {len(keywords)} scraping jobs.',
                'job_ids': individual_job_ids,
                'bulk_job_id': bulk_job_id,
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
        history = SearchHistory.objects.filter(
            search_history_is_active=True,
            search_history_is_deleted=False
        ).order_by('-search_history_created_at')
        
        history_data = []
        for item in history:
            history_data.append({
                'search_history_id': item.search_history_id,
                'search_history_query': item.search_history_query,
                'search_history_keyword': item.search_history_keyword,
                'search_history_result_count': item.search_history_result_count,
                'search_history_storage_size': item.search_history_storage_size,
                'search_history_created_at': item.search_history_created_at
            })
        
        return JsonResponse(history_data, safe=False)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

# Download Search History Data
def download_search_history_api(request, search_id):
    try:
        search_history = SearchHistory.objects.get(
            search_history_id=search_id,
            search_history_is_active=True,
            search_history_is_deleted=False
        )
        
        leads = BusinessLead.objects.filter(
            business_leads_keyword=search_history.search_history_keyword,
            business_leads_is_active=True,
            business_leads_is_deleted=False
        ).order_by('-business_leads_created_at')
        
        serializer = BusinessLeadSerializer(leads, many=True)
        return JsonResponse(serializer.data, safe=False)
        
    except SearchHistory.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'Search history not found.'}, status=404)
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