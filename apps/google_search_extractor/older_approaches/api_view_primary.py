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

from ..models import SearchJob
from .serializers_primary import SearchJobDetailSerializer, SearchJobCreateSerializer
# --- Import BOTH tasks ---
from .task_primary import process_search_job_batch, start_multiple_searches_task, fetch_more_results_task

class SearchJobCreateAPIView(generics.CreateAPIView):
    queryset = SearchJob.objects.all()
    serializer_class = SearchJobCreateSerializer

    def perform_create(self, serializer):
        # A unique batch_id is assigned by the model's default
        job = serializer.save(searchjob_status='pending')
        # Single search calls the worker task directly
        process_search_job_batch.delay(job_id=job.id, urls_to_fetch=40)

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


class MultiSearchJobCreateAPIView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)
    def post(self, request, *args, **kwargs):
        keywords_text = request.data.get('keywords')
        uploaded_file = request.data.get('file')
        keywords_list = set()
        
        if keywords_text:
            keywords_from_text = [k.strip() for k in keywords_text.split(',')]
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
            # 2. Assign the same batch_id to every job created here.
            job = SearchJob.objects.create(
                searchjob_keyword=keyword, 
                searchjob_status='pending',
                searchjob_batch_id=batch_id 
            )
            job_ids.append(job.id)
            created_jobs_info.append({'id': job.id, 'keyword': keyword})
        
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