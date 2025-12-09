import os
import csv
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse, Http404
from django.views import View
from .models import SearchJob, ResultUrl, ContactInfo
from django.http import JsonResponse
import json
from django.urls import reverse
import gspread
from oauth2client.service_account import ServiceAccountCredentials


def push_to_gsheet(spreadsheet_id, rows, creds_json_path):
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name(creds_json_path, scope)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(spreadsheet_id).sheet1
    for row in rows:
        sheet.append_row(row)

# ===================================================================
# ORIGINAL VIEWS (Server-Side Rendered)
# These views handle the original form submission and data rendering.
# ===================================================================




class JobDetailView(View):
    def get(self, request, job_id):
        job = get_object_or_404(SearchJob, id=job_id)
        return render(request, 'job_detail.html', {'job': job})


class JobStatusView(View):
    """
    This view is used by the original job_detail.html to fetch status updates.
    """
    def get(self, request, job_id):
        job = get_object_or_404(SearchJob, id=job_id)
        
        results_data = []
        for ru in job.urls.all():
            contacts_data = []
            for contact in ru.contacts.all():
                contacts_data.append({
                    'kind': contact.contactinfo_kind,
                    'value': contact.contactinfo_value
                })
            results_data.append({
                'url': ru.resulturl_url,
                'contacts': contacts_data
            })
            
        data = {
            'status': job.searchjob_status,
            'results': results_data
        }
        return JsonResponse(data)


def export_csv(request, pk):
    """
    --- MODIFIED: Added 'Company Name' to the export. ---
    """
    job = get_object_or_404(SearchJob, id=pk)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="job_{job.id}_results.csv"'
    writer = csv.writer(response)
    
    # --- NEW: Added 'Company Name' to header ---
    writer.writerow(['URL', 'Title', 'Header', 'Company Name', 'Email', 'Phone', 'Facebook', 'LinkedIn', 'Instagram'])
    
    for ru in job.urls.all():
        contacts = {
            'email': [], 'phone': [], 'social:facebook': [],
            'social:linkedin': [], 'social:instagram': []
        }
        for c in ru.contacts.all():
            if c.contactinfo_kind in contacts:
                contacts[c.contactinfo_kind].append(c.contactinfo_value)
        
        writer.writerow([
            ru.resulturl_url,
            ru.resulturl_title,
            ru.resulturl_header,
            # --- NEW: Added company name to row ---
            ru.resulturl_company_name,
            ', '.join(contacts['email']),
            ', '.join(contacts['phone']),
            ', '.join(contacts['social:facebook']),
            ', '.join(contacts['social:linkedin']),
            ', '.join(contacts['social:instagram']),
        ])
        
    return response


# --- NEW VIEW FOR BATCH CSV EXPORT ---
def export_batch_csv(request, batch_id):
    """
    Exports a single combined CSV for all jobs matching a given batch_id.
    --- MODIFIED: Added 'Company Name' to the export. ---
    """
    # Eagerly fetch related urls and contacts to optimize database queries
    jobs_in_batch = SearchJob.objects.filter(searchjob_batch_id=batch_id).prefetch_related('urls__contacts')

    if not jobs_in_batch.exists():
        raise Http404("No jobs found for the provided batch ID.")

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="batch_{batch_id}_results.csv"'
    writer = csv.writer(response)
    
    # Add 'Keyword' and 'Company Name' as the first columns
    writer.writerow(['Keyword', 'URL', 'Company Name', 'Email', 'Phone', 'Facebook', 'LinkedIn', 'Instagram'])
    
    for job in jobs_in_batch:
        for ru in job.urls.all():
            contacts = {
                'email': [], 'phone': [], 'social:facebook': [],
                'social:linkedin': [], 'social:instagram': []
            }
            for c in ru.contacts.all():
                if c.contactinfo_kind in contacts:
                    contacts[c.contactinfo_kind].append(c.contactinfo_value)
            
            writer.writerow([
                job.searchjob_keyword, # The keyword from the parent job
                ru.resulturl_url,
                # --- NEW: Added company name to row ---
                ru.resulturl_company_name,
                ', '.join(contacts['email']),
                ', '.join(contacts['phone']),
                ', '.join(contacts['social:facebook']),
                ', '.join(contacts['social:linkedin']),
                ', '.join(contacts['social:instagram']),
            ])
            
    return response




# ============================= Views for Frontend ===============================
# apps/google_search_extractor/views.py
 
from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse, Http404
from .models import SearchJob
import csv
 
# ===================================================================
# NEW UI-FOCUSED VIEWS
# ===================================================================
 
def dashboard_view(request):
    """Renders the main dashboard page, which will list all search batches."""
    return render(request, 'google_search_extractor/dashboard.html')
 
def new_search_view(request):
    """Renders the page for creating new single or bulk search jobs."""
    return render(request, 'google_search_extractor/new_search.html')
 
def search_extractor_results_view(request):
    """Renders the page that will display all Google Search Extractor results."""
    return render(request, 'google_search_extractor/search_extractor_results.html')
 
 
def job_detail_view(request, pk):
    """
    Renders the detail page for a SINGLE job.
    Passes the job's primary key (pk) to the template for JavaScript to use.
    """
    return render(request, 'google_search_extractor/job_detail.html', {'job_id': pk})
 
 
def start_company_extractor(request):
    """Start company extractor for single company"""
    if request.method == 'POST':
        data = json.loads(request.body)
        company_name = data.get('company_name')
       
        if not company_name:
            return JsonResponse({'error': 'Company name is required'}, status=400)
       
        try:
            from apps.google_company_extractor.models import CompanyQuery
            from apps.google_company_extractor.views import execute_company_search
            import threading
           
            # Create company query - UPDATED FIELD NAMES
            cq = CompanyQuery.objects.create(
                company_query_query_text=company_name.strip(),
                company_query_max_results=50
            )
           
            # Start search in background
            thread = threading.Thread(target=execute_company_search, args=(cq.pk,))
            thread.daemon = True
            thread.start()
           
            return JsonResponse({
                'success': True,
                'message': f'Company extractor started for {company_name}',
                'query_id': cq.pk,
                'redirect_url': f'/company/result/{cq.pk}/'
            })
           
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
   
    return JsonResponse({'error': 'Method not allowed'}, status=405)
 
def start_bulk_company_extractor(request):
    """Start bulk company extractor for all companies in current page"""
    if request.method == 'POST':
        data = json.loads(request.body)
        company_names = data.get('company_names', [])
       
        if not company_names:
            return JsonResponse({'error': 'No companies provided'}, status=400)
       
        try:
            from apps.google_company_extractor.models import BulkSearchJob, CompanyQuery
            from apps.google_company_extractor.views import run_bulk_search_in_background
            import threading
           
            # Create bulk job - UPDATED FIELD NAME
            job = BulkSearchJob.objects.create(bulk_search_job_status="pending")
           
            # Create company queries - UPDATED FIELD NAMES
            for company_name in company_names:
                CompanyQuery.objects.create(
                    company_query_query_text=company_name.strip(),
                    company_query_bulk_job=job,
                    company_query_max_results=25
                )
           
            # Start bulk search in background
            thread = threading.Thread(target=run_bulk_search_in_background, args=(job.pk,))
            thread.daemon = True
            thread.start()
           
            return JsonResponse({
                'success': True,
                'message': f'Bulk company extractor started for {len(company_names)} companies',
                'job_id': job.pk,
                'redirect_url': f'/company/bulk/status/{job.pk}/'
            })
           
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
   
    return JsonResponse({'error': 'Method not allowed'}, status=405)