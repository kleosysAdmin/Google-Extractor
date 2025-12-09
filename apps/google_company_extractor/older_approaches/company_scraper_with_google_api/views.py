from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Company, CompanyData
import json
import csv
import pandas as pd
from io import BytesIO

from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse, HttpResponseRedirect
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Q, Count, Avg, Sum
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone


from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Company, CompanyData
from .services.data_extractor import CompanyDataExtractor
import json
import csv
import pandas as pd
from io import BytesIO

def index(request):
    """Main page with company input form"""
    companies = Company.objects.all().order_by('-created_at')[:10]
    return render(request, 'company_scraper/index.html', {'companies': companies})
def extract_company_data(request):
    """Handle company data extraction"""
    if request.method == 'POST':
        company_name = request.POST.get('company_name', '').strip()
        
        if not company_name:
            return render(request, 'company_scraper/index.html', {
                'error': 'Please enter a company name',
                'companies': Company.objects.all().order_by('-created_at')[:10]
            })
        
        try:
            # Initialize data extractor
            extractor = CompanyDataExtractor()
            
            # Extract data
            extracted_data = extractor.extract_company_data(company_name)
            
            if 'error' in extracted_data:
                return render(request, 'company_scraper/index.html', {
                    'error': extracted_data['error'],
                    'companies': Company.objects.all().order_by('-created_at')[:10]
                })
            
            # Use legal name if available, otherwise use search keyword
            actual_company_name = extracted_data.get('legal_name') or extracted_data['company_name']
            
            # Save to database
            company, created = Company.objects.get_or_create(
                name=actual_company_name,
                defaults={
                    'search_keyword': company_name,
                    'official_website': extracted_data.get('official_website')
                }
            )
            
            # Create company data entry
            company_data = CompanyData.objects.create(
                company=company,
                emails=extracted_data['emails'],
                phone_numbers=extracted_data['phone_numbers'],
                addresses=extracted_data['addresses'],
                cin_number=extracted_data['cin_number'],
                registration_number=extracted_data['registration_number'],
                founders=extracted_data['founders'],
                founded_year=extracted_data['founded_year'],
                industry_type=extracted_data['industry_type'],
                social_media_links=extracted_data['social_media_links'],
                company_websites=extracted_data['scraped_websites'],
                extracted_urls=extracted_data['scraped_websites'],
                raw_data=extracted_data
            )
            
            # Prepare context for template
            context = {
                'company': company,
                'company_data': company_data,
                'extracted_data': extracted_data,
                'search_results': extracted_data.get('search_results', [])[:10],
                'companies': Company.objects.all().order_by('-created_at')[:10]
            }
            
            return render(request, 'company_scraper/results.html', context)
            
        except Exception as e:
            return render(request, 'company_scraper/index.html', {
                'error': f'Error extracting data: {str(e)}',
                'companies': Company.objects.all().order_by('-created_at')[:10]
            })
    
    return redirect('index')
def company_list(request):
    """Display all companies in a table with enhanced statistics"""
    companies = Company.objects.all().order_by('-created_at')
    company_data_list = []
    
    # Calculate statistics
    total_companies = companies.count()
    companies_with_data = 0
    total_emails = 0
    total_phones = 0
    
    for company in companies:
        try:
            latest_data = CompanyData.objects.filter(company=company).latest('created_at')
            company_data_list.append({
                'company': company,
                'data': latest_data
            })
            companies_with_data += 1
            total_emails += len(latest_data.emails)
            total_phones += len(latest_data.phone_numbers)
        except CompanyData.DoesNotExist:
            company_data_list.append({
                'company': company,
                'data': None
            })
    
    # Pagination
    paginator = Paginator(company_data_list, 20)  # Show 20 companies per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'company_scraper/company_list.html', {
        'company_data_list': page_obj,
        'page_obj': page_obj,
        'is_paginated': paginator.num_pages > 1,
        'total_companies': total_companies,
        'companies_with_data': companies_with_data,
        'total_emails': total_emails,
        'total_phones': total_phones,
    })

def company_detail(request, company_id):
    """Show detailed view of a company's extracted data"""
    company = get_object_or_404(Company, id=company_id)
    company_data = CompanyData.objects.filter(company=company).order_by('-created_at').first()
    
    # Prepare financial info from raw_data if available
    if company_data and company_data.raw_data and 'financial_info' in company_data.raw_data:
        financial_info = company_data.raw_data.get('financial_info', {})
    else:
        financial_info = {}
    
    context = {
        'company': company,
        'company_data': company_data,
        'financial_info': financial_info,
    }
    
    return render(request, 'company_scraper/company_detail.html', context)

def export_company_data(request, export_format):
    """Enhanced export functionality with comprehensive data"""
    companies = Company.objects.all()
    
    data = []
    for company in companies:
        try:
            company_data = CompanyData.objects.filter(company=company).latest('created_at')
            
            # Enhanced data extraction for export
            export_row = {
                'Company Name': company.name,
                'Official Website': company.official_website or '',
                'Search Keyword': company.search_keyword,
                'Emails': '; '.join(company_data.emails) if company_data.emails else '',
                'Phone Numbers': '; '.join(company_data.phone_numbers) if company_data.phone_numbers else '',
                'Addresses': '; '.join(company_data.addresses) if company_data.addresses else '',
                'CIN Number': company_data.cin_number or '',
                'Registration Number': company_data.registration_number or '',
                'Founders': '; '.join(company_data.founders) if company_data.founders else '',
                'Founded Year': company_data.founded_year or '',
                'Industry Type': company_data.industry_type or '',
                'Company Type': company_data.company_type or '',
                'Social Media Links': json.dumps(company_data.social_media_links) if company_data.social_media_links else '',
                'Extraction Date': company_data.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                'Total Websites Scraped': len(company_data.company_websites) if company_data.company_websites else 0,
                'Data Sources': '; '.join(company_data.extracted_urls[:3]) if company_data.extracted_urls else '',
            }
            
            data.append(export_row)
            
        except CompanyData.DoesNotExist:
            # Include companies without data
            data.append({
                'Company Name': company.name,
                'Official Website': company.official_website or '',
                'Search Keyword': company.search_keyword,
                'Emails': '',
                'Phone Numbers': '',
                'Addresses': '',
                'CIN Number': '',
                'Registration Number': '',
                'Founders': '',
                'Founded Year': '',
                'Industry Type': '',
                'Company Type': '',
                'Social Media Links': '',
                'Extraction Date': '',
                'Total Websites Scraped': 0,
                'Data Sources': '',
            })
    
    if export_format == 'excel':
        df = pd.DataFrame(data)
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Company Data', index=False)
            
            # Auto-adjust column widths
            worksheet = writer.sheets['Company Data']
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        output.seek(0)
        
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="company_data_export.xlsx"'
        return response
        
    elif export_format == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="company_data_export.csv"'
        
        if data:
            writer = csv.DictWriter(response, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        
        return response
    
    return HttpResponse("Invalid export format", status=400)