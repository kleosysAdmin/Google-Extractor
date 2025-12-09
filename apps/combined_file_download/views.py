import pandas as pd
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
import json
import io
from apps.google_search_extractor.models import SearchJob
from apps.google_my_business.models import ScrapeJob
from apps.google_company_extractor.models import BulkSearchJob
from .models import CombinedSearchJob

def combined_download_dashboard(request):
    """Main dashboard for combined downloads"""
    searches = CombinedSearchJob.objects.all().order_by('-created_at')
    
    search_details = []
    for search in searches:
        search.update_status()  # Force update status on each page load
        keywords = {
            'search': [],
            'gmb': [],
            'company': []
        }
        
        # Get Search Extractor keywords
        if search.search_extractor_batch and search.search_extractor_batch.searchjob_batch_id:
            se_jobs = SearchJob.objects.filter(searchjob_batch_id=search.search_extractor_batch.searchjob_batch_id)
            keywords['search'] = list(se_jobs.values_list('searchjob_keyword', flat=True))

        # Get GMB Extractor keywords
        if search.gmb_extractor_batch and search.gmb_extractor_batch.scrape_jobs_query:
            try:
                gmb_query_data = json.loads(search.gmb_extractor_batch.scrape_jobs_query)
                if isinstance(gmb_query_data, dict) and 'queries' in gmb_query_data:
                    keywords['gmb'] = gmb_query_data['queries']
            except (json.JSONDecodeError, TypeError):
                pass

        # Get Company Extractor keywords
        if search.company_extractor_batch:
            comp_queries = search.company_extractor_batch.queries.all()
            keywords['company'] = list(comp_queries.values_list('company_query_query_text', flat=True))
            
        all_keywords = set(keywords['search'] + keywords['gmb'] + keywords['company'])
        
        search_details.append({
            'job': search,
            'keywords': sorted(list(all_keywords))
        })

    return render(request, 'combined_file_download/dashboard.html', {'searches_with_details': search_details})

@csrf_exempt
def create_combined_search(request):
    """Create a new combined search record when all extractors start"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            search_batch_id = data.get('search_batch_id')
            gmb_batch_id = data.get('gmb_batch_id')
            company_batch_id = data.get('company_batch_id')

            if not all([search_batch_id, gmb_batch_id, company_batch_id]):
                return JsonResponse({
                    'status': 'error',
                    'message': 'Missing one or more required batch IDs from the frontend.'
                }, status=400)

            try:
                # CORRECTED: Use the correct field names for lookup
                search_job = SearchJob.objects.filter(searchjob_batch_id=search_batch_id).order_by('searchjob_created_at').first()
                if not search_job:
                    raise SearchJob.DoesNotExist
                
                gmb_job = ScrapeJob.objects.get(scrape_jobs_unique_id=gmb_batch_id)                
                # CORRECTED: BulkSearchJob uses primary key directly
                company_job = BulkSearchJob.objects.get(pk=company_batch_id)

            except (SearchJob.DoesNotExist, ScrapeJob.DoesNotExist, BulkSearchJob.DoesNotExist) as e:
                return JsonResponse({
                    'status': 'error',
                    'message': f'Could not find a corresponding job in the database. Error: {str(e)}'
                }, status=404)

            combined_job = CombinedSearchJob.objects.create(
                search_extractor_batch=search_job,
                gmb_extractor_batch=gmb_job,
                company_extractor_batch=company_job,
                status='running'
            )
            
            return JsonResponse({
                'status': 'success',
                'combined_id': str(combined_job.combined_id),
                'message': 'Combined search tracking started'
            })
            
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'message': f'Failed to create combined search: {str(e)}'
            }, status=400)
    
    return JsonResponse({'status': 'error', 'message': 'Invalid method'}, status=405)

def get_combined_searches(request):
    """Get all combined searches for the dashboard - FIXED STATUS UPDATES"""
    try:
        combined_searches = CombinedSearchJob.objects.all().order_by('-created_at')
        
        searches_data = []
        for search in combined_searches:
            search.update_status()
            
            searches_data.append({
                'combined_id': str(search.combined_id),
                'created_at': search.created_at.isoformat(),
                'status': search.status,
                'search_status': search.search_extractor_batch.searchjob_status if search.search_extractor_batch else 'N/A',
                'gmb_status': search.gmb_extractor_batch.scrape_jobs_status if search.gmb_extractor_batch else 'N/A',
                # CORRECTED: Use the actual field name from BulkSearchJob
                'company_status': search.company_extractor_batch.bulk_search_job_status if search.company_extractor_batch else 'N/A',
            })
        
        return JsonResponse({'searches': searches_data})
        
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

def get_search_extractor_data(search_job):
    """Extract data from SearchJob and its related models"""
    from apps.google_search_extractor.models import ResultUrl, ContactInfo
    
    data = []
    result_urls = ResultUrl.objects.filter(resulturl_job=search_job).prefetch_related('contacts')
    
    for url in result_urls:
        row = {
            'keyword': search_job.searchjob_keyword,
            'url': url.resulturl_url,
            'title': url.resulturl_title,
            'header': url.resulturl_header,
            'page_number': url.resulturl_page_number,
            'rank': url.resulturl_rank_on_page,
        }
        
        # Add contact info
        for contact in url.contacts.all():
            row[contact.contactinfo_kind] = contact.contactinfo_value
        
        data.append(row)
    
    return pd.DataFrame(data)

def get_gmb_extractor_data(scrape_job):
    """Extract data from GMB ScrapeJob and BusinessLead - FIXED QUERY MATCHING"""
    from apps.google_my_business.models import BusinessLead
    
    data = []
    
    try:
        # Parse the bulk query to get individual queries
        import json
        query_data = json.loads(scrape_job.scrape_jobs_query)
        queries = query_data.get('queries', [])
        
        print(f"Processing GMB bulk job with queries: {queries}")
        
        # Get leads for ALL queries in the bulk
        for query in queries:
            business_leads = BusinessLead.objects.filter(
                business_leads_keyword=query,
                business_leads_is_active=True,
                business_leads_is_deleted=False
            )
            
            print(f"Found {business_leads.count()} leads for query: '{query}'")
            
            for lead in business_leads:
                data.append({
                    'keyword': lead.business_leads_keyword,
                    'business_name': lead.business_leads_name,
                    'address': lead.business_leads_address,
                    'phone': lead.business_leads_phone_number,
                    'email': lead.business_leads_email,
                    'website': lead.business_leads_website,
                    'rating': lead.business_leads_rating,
                })
        
        print(f"Total GMB data rows: {len(data)}")
        
    except Exception as e:
        print(f"Error in get_gmb_extractor_data: {e}")
        # Fallback: try to get any leads with similar keywords
        try:
            if queries:
                fallback_leads = BusinessLead.objects.filter(
                    business_leads_keyword__icontains=queries[0],
                    business_leads_is_active=True,
                    business_leads_is_deleted=False
                )
                for lead in fallback_leads:
                    data.append({
                        'keyword': lead.business_leads_keyword,
                        'business_name': lead.business_leads_name,
                        'address': lead.business_leads_address,
                        'phone': lead.business_leads_phone_number,
                        'email': lead.business_leads_email,
                        'website': lead.business_leads_website,
                        'rating': lead.business_leads_rating,
                    })
                print(f"Fallback found {len(data)} leads")
        except Exception as fallback_error:
            print(f"Fallback also failed: {fallback_error}")
    
    return pd.DataFrame(data)

def get_company_extractor_data(bulk_job):
    """Extract data from Company BulkSearchJob and related models"""
    from apps.google_company_extractor.models import CompanyQuery, ExtractedSite, ContactInfo
    
    data = []
    company_queries = CompanyQuery.objects.filter(company_query_bulk_job=bulk_job).prefetch_related('sites__contacts')
    
    for query in company_queries:
        for site in query.sites.all():
            row = {
                'company_name': query.company_query_query_text,
                'discovered_name': query.company_query_discovered_name,
                'founder': query.company_query_founder_name,
                'founded_year': query.company_query_founded_year,
                'website_url': site.extracted_site_url,
                'website_title': site.extracted_site_title,
                'is_official': site.extracted_site_is_official,
            }
            
            # Add contact info from the site
            for contact in site.contacts.all():
                if contact.contact_info_emails:
                    row['emails'] = contact.contact_info_emails
                if contact.contact_info_phones:
                    row['phones'] = contact.contact_info_phones
                if contact.contact_info_addresses and contact.contact_info_addresses != 'No address available':
                    row['addresses'] = contact.contact_info_addresses
                if contact.contact_info_registration_numbers:
                    row['registration_numbers'] = contact.contact_info_registration_numbers
            
            data.append(row)
    
    return pd.DataFrame(data)

def download_combined_csv(request, combined_id):
    """Download combined data as Excel file with 3 tabs"""
    try:
        combined_job = CombinedSearchJob.objects.get(combined_id=combined_id)
        
        # Update status before download
        combined_job.update_status()
        
        if combined_job.status != 'completed':
            return JsonResponse({
                'status': 'error', 
                'message': f'All extractors have not completed yet. Current status: {combined_job.status}'
            }, status=400)
        
        # Create Excel file with multiple sheets
        excel_buffer = io.BytesIO()
        
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            # SEARCH EXTRACTOR DATA
            if combined_job.search_extractor_batch:
                search_data = get_search_extractor_data(combined_job.search_extractor_batch)
                if not search_data.empty:
                    # Clean and format search data
                    search_clean_data = []
                    for _, row in search_data.iterrows():
                        clean_row = {
                            'Keyword': row.get('keyword', ''),
                            'URL': row.get('url', ''),
                            'Title': row.get('title', ''),
                            'Header': row.get('header', ''),
                            'Emails': row.get('email', ''),
                            'Phones': row.get('phone', ''),
                            'Social Links': row.get('social', ''),
                            'LinkedIn': row.get('social:linkedin', ''),
                            'Facebook': row.get('social:facebook', ''),
                            'Instagram': row.get('social:instagram', ''),
                            'Twitter': row.get('social:twitter', ''),
                            'Page Number': row.get('page_number', ''),
                            'Rank': row.get('rank', ''),
                        }
                        search_clean_data.append(clean_row)
                    
                    search_df = pd.DataFrame(search_clean_data)
                    search_df.to_excel(writer, sheet_name='Search Results', index=False)
            
            # TAB 2: GMB EXTRACTOR DATA
            if combined_job.gmb_extractor_batch:
                gmb_data = get_gmb_extractor_data(combined_job.gmb_extractor_batch)
                if not gmb_data.empty:
                    # Clean and format GMB data
                    gmb_clean_data = []
                    for _, row in gmb_data.iterrows():
                        clean_row = {
                            'Keyword': row.get('keyword', ''),
                            'Business Name': row.get('business_name', ''),
                            'Address': row.get('address', ''),
                            'Phone': row.get('phone', ''),
                            'Email': row.get('email', ''),
                            'Website': row.get('website', ''),
                            'Rating': row.get('rating', ''),
                        }
                        gmb_clean_data.append(clean_row)
                    
                    gmb_df = pd.DataFrame(gmb_clean_data)
                    gmb_df.to_excel(writer, sheet_name='GMB Results', index=False)
            
            # TAB 3: COMPANY EXTRACTOR DATA
            if combined_job.company_extractor_batch:
                company_data = get_company_extractor_data(combined_job.company_extractor_batch)
                if not company_data.empty:
                    # Clean and format company data
                    company_clean_data = []
                    for _, row in company_data.iterrows():
                        clean_row = {
                            'Company Name': row.get('company_name', ''),
                            'Discovered Name': row.get('discovered_name', ''),
                            'Founder': row.get('founder', ''),
                            'Founded Year': row.get('founded_year', ''),
                            'Website URL': row.get('website_url', ''),
                            'Website Title': row.get('website_title', ''),
                            'Is Official': row.get('is_official', ''),
                            'Emails': row.get('emails', ''),
                            'Phones': row.get('phones', ''),
                            'Addresses': row.get('addresses', ''),
                            'Registration Numbers': row.get('registration_numbers', ''),
                        }
                        company_clean_data.append(clean_row)
                    
                    company_df = pd.DataFrame(company_clean_data)
                    company_df.to_excel(writer, sheet_name='Company Results', index=False)
        
        excel_buffer.seek(0)
        
        response = HttpResponse(
            excel_buffer.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename="combined_data_{combined_id}.xlsx"'
        
        return response
        
    except CombinedSearchJob.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'Combined search not found'}, status=404)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)