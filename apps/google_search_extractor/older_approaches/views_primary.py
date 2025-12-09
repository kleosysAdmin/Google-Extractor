import os
import csv
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse, Http404
from django.views import View
from .forms import KeywordForm
from ..models import SearchJob, ResultUrl, ContactInfo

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

class SearchView(View):
    def get(self, request):
        form = KeywordForm()
        return render(request, 'search_form.html', {'form': form})

    def post(self, request):
        form = KeywordForm(request.POST)
        if form.is_valid():
            kw = form.cleaned_data['keyword']
            max_urls = form.cleaned_data['max_urls']
            
            job = SearchJob.objects.create(
                searchjob_keyword=kw, 
                searchjob_max_urls=max_urls,
                searchjob_status='pending'
            )
            
            # This is a reference to a non-existent task in the provided context.
            # Assuming it should be process_search_job_batch.
            from .task_primary import process_search_job_batch
            process_search_job_batch.delay(job_id=job.id, urls_to_fetch=max_urls)
            return redirect(reverse('job_detail', args=[job.id]))
            
        return render(request, 'search_form.html', {'form': form})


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
    job = get_object_or_404(SearchJob, id=pk)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="job_{job.id}_results.csv"'
    writer = csv.writer(response)
    
    writer.writerow(['URL', 'Title', 'Header', 'Email', 'Phone', 'Facebook', 'LinkedIn', 'Instagram'])
    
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
    """
    # Eagerly fetch related urls and contacts to optimize database queries
    jobs_in_batch = SearchJob.objects.filter(searchjob_batch_id=batch_id).prefetch_related('urls__contacts')

    if not jobs_in_batch.exists():
        raise Http404("No jobs found for the provided batch ID.")

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="batch_{batch_id}_results.csv"'
    writer = csv.writer(response)
    
    # Add 'Keyword' as the first column
    writer.writerow(['Keyword', 'URL', 'Email', 'Phone', 'Facebook', 'LinkedIn', 'Instagram'])
    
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
                ', '.join(contacts['email']),
                ', '.join(contacts['phone']),
                ', '.join(contacts['social:facebook']),
                ', '.join(contacts['social:linkedin']),
                ', '.join(contacts['social:instagram']),
            ])
            
    return response

# ===================================================================
# NEW VIEWS FOR API-DRIVEN FRONTEND (Client-Side Rendered)
# ===================================================================

def dashboard_view(request):
    """
    Renders the HTML shell for the new dashboard.
    """
    return render(request, 'dashboard.html')


def api_search_view(request):
    """
    Renders the search form for the API-driven frontend.
    """
    return render(request, 'api_search_form.html')

def api_job_list_view(request):
    """
    Renders the page that will list all search jobs.
    """
    return render(request, 'api_job_list.html')

def api_job_detail_view(request, pk):
    """
    Renders the detail page for a single job.
    Passes the job's primary key (pk) to the template context,
    which JavaScript will use to fetch data from the API.
    """
    return render(request, 'api_job_detail.html', {'job_id': pk})


def api_multi_search_view(request):
    """
    Renders the page for creating multiple search jobs at once.
    """
    return render(request, 'frontend/api_multi_search_form.html')