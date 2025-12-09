import csv
import io
import pandas as pd
import uuid # Import uuid for batch IDs
from collections import OrderedDict
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Sum, F, Min
from .models import SearchJob
from .serializers import SearchJobDetailSerializer, SearchJobCreateSerializer
from .tasks import process_search_job_batch, start_multiple_searches_task, fetch_more_results_task

class SearchJobCreateAPIView(APIView):
    """
    Search job creation that NEVER creates duplicate entries for same keyword
    """
    def post(self, request, *args, **kwargs):
        keyword = request.data.get('keyword', '').strip()
        max_urls = int(request.data.get('max_urls', 20))
        
        if not keyword:
            return Response(
                {"error": "Keyword is required."}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ALWAYS use existing job if available
        existing_job = SearchJob.objects.filter(
            searchjob_keyword=keyword
        ).order_by('-searchjob_created_at').first()
        
        if existing_job:
            print(f"Using existing job {existing_job.id} for keyword: '{keyword}'")
            
            # If job is not done, process it to check for new URLs
            if existing_job.searchjob_status in ['pending', 'running', 'fetching_more']:
                # Job is already processing, just return it
                pass
            elif existing_job.searchjob_status == 'done':
                # Check if we need to fetch more results
                current_count = existing_job.urls.count()
                if current_count < max_urls:
                    print(f"Job {existing_job.id} has only {current_count} URLs, need {max_urls}. Fetching more...")
                    existing_job.searchjob_status = 'fetching_more'
                    existing_job.searchjob_max_urls = max_urls
                    existing_job.save()
                    fetch_more_results_task.delay(job_id=existing_job.id, results_to_add=(max_urls - current_count))
                else:
                    print(f"Job {existing_job.id} already has {current_count} URLs (required: {max_urls})")
            else:  # failed status
                # Restart failed job
                existing_job.searchjob_status = 'pending'
                existing_job.save()
                process_search_job_batch.delay(job_id=existing_job.id, urls_to_fetch=max_urls)
            
            serializer = SearchJobDetailSerializer(existing_job)
            return Response(serializer.data, status=status.HTTP_200_OK)
        else:
            # Create new job ONLY if no existing job found
            job = SearchJob.objects.create(
                searchjob_keyword=keyword,
                searchjob_status='pending',
                searchjob_max_urls=max_urls
            )
            print(f"Created new job {job.id} for keyword: '{keyword}'")
            
            # Start processing
            process_search_job_batch.delay(job_id=job.id, urls_to_fetch=max_urls)
            
            serializer = SearchJobDetailSerializer(job)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

class SearchJobListAPIView(generics.ListAPIView):
    queryset = SearchJob.objects.order_by('-searchjob_created_at')
    serializer_class = SearchJobDetailSerializer

class SearchJobDetailAPIView(generics.RetrieveAPIView):
    queryset = SearchJob.objects.all()
    serializer_class = SearchJobDetailSerializer
    lookup_field = 'pk'



class SearchJobFetchMoreAPIView(APIView):
    """
    An endpoint to trigger fetching more results for an EXISTING job.
    """
    def post(self, request, pk):
        try:
            job = SearchJob.objects.get(pk=pk)

            if job.searchjob_status in ['running', 'fetching_more', 'pending']:
                return Response(
                    {"error": "A fetch operation is already in progress for this job."},
                    status=status.HTTP_409_CONFLICT
                )
            
            # Call the new, dedicated task for loading more results.
            fetch_more_results_task.delay(job_id=job.id, results_to_add=40)
            
            return Response(
                {"message": "Task initiated to find and add more results to this job."},
                status=status.HTTP_202_ACCEPTED
            )
            
        except SearchJob.DoesNotExist:
            return Response({"error": "Job not found."}, status=status.HTTP_404_NOT_FOUND)


class SearchJobRestartAPIView(APIView):
    """
    An endpoint to restart a failed job.
    """
    def post(self, request, pk):
        try:
            job = SearchJob.objects.get(pk=pk)
            
            # Only allow restarting failed jobs
            if job.searchjob_status != 'failed':
                return Response(
                    {"error": f"Job cannot be restarted. Current status: {job.searchjob_status}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Reset job status and clear any existing results
            job.searchjob_status = 'pending'
            job.searchjob_urls_fetched_count = 0
            job.searchjob_total_data_consumed_kb = 0
            job.save()
            
            # Clear existing results for this job
            job.urls.all().delete()
            
            # Start the job processing
            from .tasks import process_search_job_batch
            process_search_job_batch.delay(job_id=job.id, urls_to_fetch=job.searchjob_max_urls or 40)
            
            return Response(
                {
                    "message": "Job restarted successfully.",
                    "job_id": job.id,
                    "status": "pending"
                },
                status=status.HTTP_202_ACCEPTED
            )
            
        except SearchJob.DoesNotExist:
            return Response({"error": "Job not found."}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response(
                {"error": f"Failed to restart job: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class MultiSearchJobCreateAPIView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)
    def post(self, request, *args, **kwargs):
        keywords_text = request.data.get('keywords')
        uploaded_file = request.data.get('file')
        keywords_list = set()
        
        if keywords_text:
            # Split by both comma and newline to handle different input formats
            keywords_from_text = []
            for line in keywords_text.split('\n'):
                for keyword in line.split(','):
                    keywords_from_text.append(keyword.strip())
            keywords_list.update(filter(None, keywords_from_text))

        if uploaded_file:
            try:
                
                if uploaded_file.name.endswith('.csv'):
                    decoded_file = uploaded_file.read().decode('utf-8')
                    reader = csv.reader(io.StringIO(decoded_file))
                    for row in reader:
                        if row: keywords_list.add(row[0].strip())
                elif uploaded_file.name.endswith(('.xls', '.xlsx')):
                    df = pd.read_excel(uploaded_file, header=None)
                    keywords_from_excel = df.iloc[:, 0].dropna().astype(str).str.strip().tolist()
                    keywords_list.update(filter(None, keywords_from_excel))
                else: return Response({"error": "Unsupported file type."}, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e: return Response({"error": f"Failed to process file: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)

        if not keywords_list:
            return Response({"error": "No keywords provided."}, status=status.HTTP_400_BAD_REQUEST)

        # 1. Generate a single, shared batch_id for this bulk operation.
        batch_id = uuid.uuid4()
        job_ids = []
        created_jobs_info = []

        for keyword in keywords_list:
            # Check if job with same keyword already exists
            existing_job = SearchJob.objects.filter(searchjob_keyword=keyword).first()
            if existing_job:
                # Use existing job
                job_ids.append(existing_job.id)
                created_jobs_info.append({'id': existing_job.id, 'keyword': keyword, 'existing': True})
                print(f"Using existing job {existing_job.id} for keyword: '{keyword}'")
            else:
                # 2. Assign the same batch_id to every job created here.
                job = SearchJob.objects.create(
                    searchjob_keyword=keyword, 
                    searchjob_status='pending',
                    searchjob_batch_id=batch_id 
                )
                job_ids.append(job.id)
                created_jobs_info.append({'id': job.id, 'keyword': keyword, 'existing': False})
                print(f"Created new job {job.id} for keyword: '{keyword}'")
        
        # 3. Call the ONE manager task and give it the list of job IDs.
        start_multiple_searches_task.delay(job_ids=job_ids, urls_to_fetch=40)

        # Return the list of jobs that were created.
        return Response(created_jobs_info, status=status.HTTP_202_ACCEPTED)


class DashboardDataAPIView(APIView):
    """
    Provides aggregated data for the new dashboard, grouped by batch_id.
    """
    def get(self, request):
        # Fetch all jobs, ordering by creation time to get the batch start time correctly.
        jobs = SearchJob.objects.order_by('searchjob_batch_id', 'searchjob_created_at')

        # Use an OrderedDict to maintain the order of batches (latest first)
        batches = OrderedDict()

        for job in jobs:
            batch_id_str = str(job.searchjob_batch_id)
            if batch_id_str not in batches:
                batches[batch_id_str] = {
                    'batch_id': batch_id_str,
                    'created_at': job.searchjob_created_at,
                    'total_storage_kb': 0,
                    'jobs': [],
                    'statuses': set() # To calculate aggregate status
                }
            
            job_data = {
                'id': job.id,
                'keyword': job.searchjob_keyword,
                'status': job.searchjob_status,
                'url_count': job.urls.count(),
                'storage_kb': job.searchjob_total_data_consumed_kb
            }
            
            batches[batch_id_str]['jobs'].append(job_data)
            batches[batch_id_str]['statuses'].add(job.searchjob_status)
            batches[batch_id_str]['total_storage_kb'] += job.searchjob_total_data_consumed_kb

        # Process the batches to determine aggregate status
        final_response = []
        for batch_id, batch_data in batches.items():
            statuses = batch_data['statuses']
            if 'running' in statuses or 'fetching_more' in statuses or 'pending' in statuses:
                batch_data['aggregate_status'] = 'running'
            elif 'failed' in statuses:
                 batch_data['aggregate_status'] = 'failed'
            else: # All must be 'done'
                batch_data['aggregate_status'] = 'done'
            
            del batch_data['statuses'] # Clean up before sending
            final_response.append(batch_data)

        # Reverse the final list to show the most recent batches first
        final_response.reverse()
        
        return Response(final_response)

import pandas as pd
import uuid
import json
import threading
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from apps.combined_file_download.models import CombinedSearchJob
 
class AllExtractorsBulkSearchAPI(APIView):
    """
    Process bulk search for all 3 extractors from a single file
    """
    parser_classes = (MultiPartParser, FormParser, JSONParser)
    def post(self, request, *args, **kwargs):
        uploaded_file = request.FILES.get('file')
        if not uploaded_file:
            return Response({"error": "No file uploaded."}, status=status.HTTP_400_BAD_REQUEST)
 
        search_job_instance_for_combined = None
        gmb_job_instance_for_combined = None
        company_job_instance_for_combined = None

        try:
            # Read and process the file
            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            elif uploaded_file.name.endswith(('.xls', '.xlsx')):
                df = pd.read_excel(uploaded_file)
            else:
                return Response({"error": "Unsupported file type. Use CSV or XLSX."}, status=status.HTTP_400_BAD_REQUEST)
 
            # Extract data for each extractor
            search_keywords = set()
            gmb_queries = set() 
            company_names = set()
 
            # Check columns and extract data
            if 'search_keyword' in df.columns:
                search_keywords.update(df['search_keyword'].dropna().astype(str).str.strip().tolist())
            if 'gmb_query' in df.columns:
                gmb_queries.update(df['gmb_query'].dropna().astype(str).str.strip().tolist())
            if 'company_name' in df.columns:
                company_names.update(df['company_name'].dropna().astype(str).str.strip().tolist())
 
            # If no specific columns, use first column for all
            if not search_keywords and not gmb_queries and not company_names:
                first_col = df.columns[0]
                all_data = df[first_col].dropna().astype(str).str.strip().tolist()
                search_keywords.update(all_data)
                gmb_queries.update(all_data)
                company_names.update(all_data)
 
            results = {
                'search_extractor': {'status': 'pending', 'job_ids': []},
                'gmb_extractor': {'status': 'pending', 'job_ids': []},
                'company_extractor': {'status': 'pending', 'job_ids': []}
            }
 
            # Start Search Extractor
            if search_keywords:
                search_batch_id = uuid.uuid4()
                search_job_ids = []
                for keyword in search_keywords:
                    # Check for existing job
                    existing_job = SearchJob.objects.filter(searchjob_keyword=keyword).first()
                    if existing_job:
                        search_job_ids.append(existing_job.id)
                        if not search_job_instance_for_combined:
                            search_job_instance_for_combined = existing_job
                        print(f"Using existing job {existing_job.id} for keyword: '{keyword}'")
                    else:
                        job = SearchJob.objects.create(
                            searchjob_keyword=keyword,
                            searchjob_status='pending',
                            searchjob_batch_id=search_batch_id
                        )
                        search_job_ids.append(job.id)
                        if not search_job_instance_for_combined:
                            search_job_instance_for_combined = job
                        print(f"Created new job {job.id} for keyword: '{keyword}'")
                
                from .tasks import start_multiple_searches_task
                start_multiple_searches_task.delay(job_ids=search_job_ids, urls_to_fetch=40)
                results['search_extractor'] = {
                    'status': 'started',
                    'job_ids': search_job_ids,
                    'batch_id': str(search_batch_id),
                    'count': len(search_keywords)
                }
 
            # Start GMB Extractor
            if gmb_queries:
                try:
                    from apps.google_my_business.models import ScrapeJob
                    from apps.google_my_business.services import scrape_gmb
                    from django.utils import timezone
                    gmb_bulk_job_id = str(uuid.uuid4())
                    gmb_job_ids = []
                    children = []
                    
                    # Create individual jobs first
                    for query in gmb_queries:
                        individual_job_id = str(uuid.uuid4())
                        individual_job = ScrapeJob.objects.create(
                            scrape_jobs_unique_id=individual_job_id,
                            scrape_jobs_query=str(query).strip(),
                            scrape_jobs_is_bulk=True,
                            scrape_jobs_status='RUNNING',
                            scrape_jobs_created_at=timezone.now()
                        )
                        children.append({'keyword': str(query).strip(), 'job_id': individual_job_id})
                        gmb_job_ids.append(individual_job_id)
                    
                    # Create bulk job with children array
                    bulk_job = ScrapeJob.objects.create(
                        scrape_jobs_unique_id=gmb_bulk_job_id,
                        scrape_jobs_query=json.dumps({
                            'type': 'bulk_all_extractors',
                            'queries': list(gmb_queries),
                            'keywords': list(gmb_queries),  # Also add keywords for compatibility
                            'total_count': len(gmb_queries),
                            'children': children
                        }),
                        scrape_jobs_is_bulk=True,
                        scrape_jobs_status='RUNNING'
                    )
                    gmb_job_instance_for_combined = bulk_job
                    
                    # Start scraping threads for each query
                    for query in gmb_queries:
                        # Find the corresponding job_id for this query
                        query_job_id = None
                        for child in children:
                            if child['keyword'] == str(query).strip():
                                query_job_id = child['job_id']
                                break
                        
                        if query_job_id:
                            thread = threading.Thread(
                                target=scrape_gmb, 
                                args=(str(query).strip(), query_job_id, str(query).strip())
                            )
                            thread.daemon = True
                            thread.start()
                    
                    results['gmb_extractor'] = {
                        'status': 'started', 
                        'job_ids': gmb_job_ids,
                        'bulk_job_id': gmb_bulk_job_id,
                        'count': len(gmb_queries)
                    }
                except Exception as e:
                    results['gmb_extractor'] = {
                        'status': 'failed',
                        'error': str(e)
                    }
 
            # Start Company Extractor
            if company_names:
                try:
                    from apps.google_company_extractor.models import BulkSearchJob, CompanyQuery
                    from apps.google_company_extractor.views import run_bulk_search_in_background
                    company_job = BulkSearchJob.objects.create(bulk_search_job_status="pending")
                    company_job_instance_for_combined = company_job
                    queries_to_create = [
                        CompanyQuery(
                            company_query_query_text=company,
                            company_query_bulk_job=company_job,
                            company_query_max_results=50
                        ) for company in company_names
                    ]
                    CompanyQuery.objects.bulk_create(queries_to_create)
                    thread = threading.Thread(target=run_bulk_search_in_background, args=(company_job.pk,))
                    thread.daemon = True
                    thread.start()
                    results['company_extractor'] = {
                        'status': 'started',
                        'job_id': company_job.pk,
                        'count': len(company_names)
                    }
                except Exception as e:
                    results['company_extractor'] = {
                        'status': 'failed', 
                        'error': str(e)
                    }
 
            return Response({
                'message': f'Bulk processing started for all extractors',
                'results': results,
                'summary': {
                    'search_keywords': len(search_keywords),
                    'gmb_queries': len(gmb_queries),
                    'company_names': len(company_names)
                }
            }, status=status.HTTP_202_ACCEPTED)
 
        except Exception as e:
            return Response({"error": f"Failed to process file: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)