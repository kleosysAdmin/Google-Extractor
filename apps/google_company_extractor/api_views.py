from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.google_company_extractor.models import CompanyQuery, BulkSearchJob
from apps.google_company_extractor.serializers import CompanyQuerySerializer, BulkSearchJobSerializer
from apps.google_company_extractor.views import execute_company_search, run_bulk_search_in_background
import threading
import pandas as pd
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.google_company_extractor.models import BulkSearchJob
from apps.google_company_extractor.serializers import BulkSearchJobSerializer
 
class BulkStatusAllAPI(APIView):
    """
    API endpoint to get all bulk jobs AND single searches for the dashboard
    """
    def get(self, request):
        # Get bulk jobs
        bulk_jobs = BulkSearchJob.objects.all().order_by('-bulk_search_job_created_at')
        
        # Get single searches (CompanyQuery with no bulk_job)
        single_searches = CompanyQuery.objects.filter(company_query_bulk_job__isnull=True).order_by('-company_query_created_at')
        
        batch_data = []
        
        # Add bulk jobs
        for job in bulk_jobs:
            total_companies = job.queries.count()
            completed_companies = job.queries.exclude(company_query_status__in=['pending', 'running']).count()
            progress = int((completed_companies / total_companies * 100)) if total_companies > 0 else 0
            
            batch_data.append({
                'id': job.id,
                'job_pk': job.id,
                'status': job.bulk_search_job_status,
                'total_searches': total_companies,
                'completed_searches': completed_companies,
                'progress': progress,
                'created_at': job.bulk_search_job_created_at.isoformat() if job.bulk_search_job_created_at else None,
                'started_at': job.bulk_search_job_created_at.isoformat() if job.bulk_search_job_created_at else None,
                'type': 'bulk'
            })
        
        # Add single searches as individual "batches"
        for search in single_searches:
            batch_data.append({
                'id': search.id,
                'job_pk': search.id, 
                'status': search.company_query_status,
                'total_searches': 1,
                'completed_searches': 1 if search.company_query_status in ['completed', 'done'] else 0,
                'progress': 100 if search.company_query_status in ['completed', 'done'] else 0,
                'created_at': search.company_query_created_at.isoformat() if search.company_query_created_at else None,
                'started_at': search.company_query_created_at.isoformat() if search.company_query_created_at else None,
                'type': 'single',
                'company_name': search.company_query_query_text
            })
        
        print(f"[DEBUG] Sending {len(batch_data)} batches (bulk: {bulk_jobs.count()}, single: {single_searches.count()})")
        return Response({
            'batches': batch_data
        })

class StartSearchAPI(APIView):
    """
    API endpoint to start a new single company search.
    Accepts a POST request with 'company_name' and optional 'max_results'.
    """
    def post(self, request):
        # Extract company name and max_results from the request data.
        company_name = request.data.get('company_name')
        max_results = request.data.get('max_results', 50)

        # Validate that company_name is provided.
        if not company_name:
            return Response({"error": "Company name is required."}, status=status.HTTP_400_BAD_REQUEST)

        # Validate that max_results is a valid integer.
        try:
            max_results = int(max_results)
        except (ValueError, TypeError):
            return Response({"error": "max_results must be an integer."}, status=status.HTTP_400_BAD_REQUEST)

        # Create a new CompanyQuery record in the database.
        cq = CompanyQuery.objects.create(
            company_query_query_text=company_name.strip(),
            company_query_max_results=max_results
        )
        
        # Start the search process in a background thread to avoid blocking the API response.
        thread = threading.Thread(target=execute_company_search, args=(cq.pk,))
        thread.daemon = True
        thread.start()

        # Return a response indicating the search has started.
        return Response({
            "message": "Search started.",
            "query_id": cq.pk,
            "status_url": f"/api/status/{cq.pk}/"
        }, status=status.HTTP_202_ACCEPTED)

class SearchStatusAPI(APIView):
    """
    API endpoint to retrieve the status and results of a specific single search.
    --- MODIFIED to include disambiguation options. ---
    """
    def get(self, request, pk):
        try:
            query = CompanyQuery.objects.get(pk=pk)
            serializer = CompanyQuerySerializer(query)
            
            data = serializer.data
                
            return Response(data)
        except CompanyQuery.DoesNotExist:
            return Response({"error": "Search query not found."}, status=status.HTTP_404_NOT_FOUND)

class ResolveDisambiguationAPI(APIView):
    """
    --- NEW API ENDPOINT ---
    API for the user to submit their choice when a search is ambiguous.
    """
    def post(self, request, pk):
        try:
            query = CompanyQuery.objects.get(pk=pk)
            selected_query = request.data.get('selected_query')

            # Update the query with the user's choice and restart it.
            query.company_query_query_text = selected_query
            query.company_query_status = 'pending'
            query.save()

            # Relaunch the background thread with the corrected query.
            thread = threading.Thread(target=execute_company_search, args=(query.pk,))
            thread.daemon = True
            thread.start()

            return Response({'message': 'Query updated. Relaunching search.'}, status=status.HTTP_202_ACCEPTED)

        except CompanyQuery.DoesNotExist:
            return Response({'error': 'Search query not found.'}, status=status.HTTP_404_NOT_FOUND)


class StartBulkSearchAPI(APIView):
    """
    API endpoint to start a new bulk company search from an uploaded file.
    Accepts a POST request with 'company_file' and optional 'max_results_bulk'.
    """
    def post(self, request):
        file_obj = request.FILES.get('company_file') or request.FILES.get('file')
        keywords_text = request.data.get('keywords')
        max_results = request.data.get('max_results_bulk', 25)
        company_list = []

        # Handle keywords from textarea
        if keywords_text:
            # Split by both comma and newline to handle different input formats
            keywords_from_text = []
            for line in keywords_text.split('\n'):
                for keyword in line.split(','):
                    keywords_from_text.append(keyword.strip())
            company_list.extend(filter(None, keywords_from_text))

        # Handle file upload
        if file_obj:
            try:
                if file_obj.name.endswith('.csv'):
                    df = pd.read_csv(file_obj)
                elif file_obj.name.endswith(('.xls', '.xlsx')):
                    df = pd.read_excel(file_obj)
                else:
                    return Response({'error': 'Unsupported file type. Please use CSV or XLSX.'}, status=status.HTTP_400_BAD_REQUEST)
                
                # Extract company names from the first column of the file.
                file_companies = df.iloc[:, 0].dropna().astype(str).tolist()
                company_list.extend(file_companies)
            except Exception as e:
                return Response({'error': f'Error processing file: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)

        # Ensure we have company names from either source
        if not company_list:
            return Response({'error': 'No company names provided. Please provide keywords or upload a file.'}, status=status.HTTP_400_BAD_REQUEST)

        # Remove duplicates while preserving order
        company_list = list(dict.fromkeys(company_list))

        # Create a BulkSearchJob and associated CompanyQuery instances.
        job = BulkSearchJob.objects.create(bulk_search_job_status="pending")
        queries_to_create = [
            CompanyQuery(company_query_query_text=name, company_query_bulk_job=job, company_query_max_results=max_results) for name in company_list
        ]
        CompanyQuery.objects.bulk_create(queries_to_create)
        
        # Start the bulk search process in a background thread.
        thread = threading.Thread(target=run_bulk_search_in_background, args=(job.pk,))
        thread.daemon = True
        thread.start()

        # Return a response indicating the bulk search has started.
        return Response({
            'message': f'Bulk search started successfully for {len(company_list)} companies.',
            'job_id': job.pk,
            'status_url': f'/api/bulk/status/{job.pk}/'
        }, status=status.HTTP_202_ACCEPTED)

class BulkStatusAPI(APIView):
    """
    API endpoint to retrieve the status and results of a bulk search job.
    Accepts a GET request with the primary key (job_pk) of the bulk job.
    """
    def get(self, request, job_pk):
        try:
            # Check if it's a bulk job or single search
            if BulkSearchJob.objects.filter(pk=job_pk).exists():
                # It's a bulk job
                job = BulkSearchJob.objects.prefetch_related('queries').get(pk=job_pk)
                
                searches_data = []
                for query in job.queries.all():
                    searches_data.append({
                        'id': query.id,
                        'keyword': query.company_query_query_text,
                        'company_name': query.company_query_query_text,
                        'status': query.company_query_status,
                        'results_count': query.sites.count(),
                        'details_found': query.sites.count()
                    })
                
                data = {
                    'id': job.id,
                    'status': job.bulk_search_job_status,
                    'searches': searches_data,
                    'type': 'bulk'
                }
            else:
                # It's a single search
                search = CompanyQuery.objects.get(pk=job_pk)
                data = {
                    'id': search.id,
                    'status': search.company_query_status,
                    'searches': [{
                        'id': search.id,
                        'keyword': search.company_query_query_text,
                        'company_name': search.company_query_query_text,
                        'status': search.company_query_status,
                        'results_count': search.sites.count(),
                        'details_found': search.sites.count()
                    }],
                    'type': 'single'
                }
            
            return Response(data)
            
        except (BulkSearchJob.DoesNotExist, CompanyQuery.DoesNotExist):
            return Response({'error': 'Job not found.'}, status=status.HTTP_404_NOT_FOUND)