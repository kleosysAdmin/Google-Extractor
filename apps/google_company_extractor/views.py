import re
import json
import threading
import traceback
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, quote
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.http import HttpResponse
from apps.google_company_extractor.forms import CompanySearchForm, BulkCompanySearchForm
from apps.google_company_extractor.models import CompanyQuery, ExtractedSite, ContactInfo, BulkSearchJob
from .utils import DebugLogger
import tldextract
from io import BytesIO, StringIO
import csv
import openpyxl
from django.conf import settings

# ==============================
# CONFIGURATION
# ==============================

SCRAPER_API_KEY = settings.SCRAPER_API_KEY

def get_scraper_api_url(target_url: str) -> str:
    """Format URL for ScraperAPI proxying."""
    return f"http://api.scraperapi.com/?api_key={SCRAPER_API_KEY}&url={quote(target_url)}"

def safe_request(url, retries=3, timeout=30):
    """Enhanced request function with retries."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 200:
                return resp
        except Exception as e:
            print(f"[WARN] Attempt {attempt+1}/{retries} failed: {e}")
            time.sleep(2)
    raise Exception(f"Failed to fetch {url}")

# ==============================
# 1. FIND OFFICIAL WEBSITE (IMPROVED)
# ==============================

def find_official_website(company_name: str):
    """Finds the first valid official website of a company from Google search results."""
    print(f"[INFO] Searching Google for: {company_name}")
    query = f"{company_name} official website"
    url = get_scraper_api_url(f"https://www.google.com/search?q={query.replace(' ', '+')}")

    try:
        resp = safe_request(url)
        soup = BeautifulSoup(resp.text, "html.parser")

        raw_links = [a.get("href", "") for a in soup.select("a") if a.get("href")]
        clean_links = []

        for href in raw_links:
            if href.startswith("/url?q="):
                href = href.split("/url?q=")[1].split("&")[0]
            if not href.startswith("http"):
                continue
            if any(bad in href.lower() for bad in [
                "google.com", "facebook.com", "linkedin.com", "twitter.com",
                "youtube.com", "instagram.com", "justdial.com", "indiamart.com",
                "glassdoor.com", "maps.google", "wikipedia.org"
            ]):
                continue
            clean_links.append(href)

        for link in clean_links:
            domain = re.sub(r"^https?://(www\.)?", "", link).split("/")[0]
            if any(w.lower() in domain.lower() for w in company_name.lower().split()):
                print(f"[INFO] Official website found: {link}")
                return link

        if clean_links:
            print(f"[INFO] Using fallback link: {clean_links[0]}")
            return clean_links[0]
    except Exception as e:
        print(f"[ERROR] Google search failed: {e}")
    return None

# ==============================
# 2. SCRAPE OFFICIAL WEBSITE (IMPROVED)
# ==============================

def clean_phone_numbers(phone_list):
    """Clean and validate phone numbers."""
    cleaned = set()
    for ph in phone_list:
        ph = re.sub(r"[^\d+]", "", ph)
        if 8 <= len(ph) <= 15:
            cleaned.add(ph)
    return list(cleaned)

def extract_social_links(soup, base_url):
    """Extract social media links with improved filtering."""
    socials = {"linkedin": [], "twitter": [], "facebook": [], "instagram": [], "youtube": [], "other": []}
    patterns = {
        "linkedin": "linkedin.com/company/",
        "twitter": ["x.com/", "twitter.com/"],
        "facebook": "facebook.com/",
        "instagram": "instagram.com/",
        "youtube": "youtube.com/"
    }
    
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"]).split("?")[0]
        if any(s in href.lower() for s in ["share", "intent", "sharer", "post", "login", "feed", "search"]):
            continue
        for key, dom in patterns.items():
            if isinstance(dom, list):
                if any(d in href for d in dom):
                    socials[key].append(href)
            elif dom in href:
                socials[key].append(href)
    
    for k in socials:
        socials[k] = list(set(socials[k]))
    return socials

def extract_from_page(soup, base_url):
    """Extract contact information from a single page with improved address detection."""
    text = soup.get_text(separator=" ")
    
    # Extract emails
    emails = list(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)))
    
    # Extract phones
    phones = clean_phone_numbers(re.findall(r"(?:\+?\d[\d\s\-\(\)]{6,}\d)", text))
    
    
    return {
        "emails": emails,
        "phones": phones,
        "social_links": extract_social_links(soup, base_url)
    }

def extract_from_official_website(url, depth=1):
    """Enhanced website scraping with better internal link handling."""
    result = {
        "emails": set(),
        "phones": set(),
        "social_links": {"linkedin": [], "twitter": [], "facebook": [], "instagram": [], "youtube": [], "other": []}
    }
    
    try:
        print(f"[INFO] Scraping main website: {url}")
        resp = safe_request(get_scraper_api_url(url))
        soup = BeautifulSoup(resp.text, "html.parser")

        data = extract_from_page(soup, url)
        result["emails"].update(data["emails"])
        result["phones"].update(data["phones"])
        for k in result["social_links"]:
            result["social_links"][k].extend(data["social_links"][k])

        # Improved internal link discovery
        internal_links = [
            urljoin(url, a["href"]) for a in soup.find_all("a", href=True)
            if any(w in a["href"].lower() for w in ["contact", "about", "team", "support", "reach"])
        ]
        
        for link in internal_links[:depth * 5]:
            print(f"[INFO] Visiting: {link}")
            try:
                sub_resp = safe_request(get_scraper_api_url(link))
                sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
                sub_data = extract_from_page(sub_soup, link)
                result["emails"].update(sub_data["emails"])
                result["phones"].update(sub_data["phones"])
                for k in result["social_links"]:
                    result["social_links"][k].extend(sub_data["social_links"][k])
                time.sleep(1)
            except Exception as e:
                print(f"[WARN] Failed {link}: {e}")
                
    except Exception as e:
        print(f"[ERROR] Website scraping failed: {e}")
    
    # Convert sets to lists
    result["emails"] = list(result["emails"])
    result["phones"] = list(result["phones"])
    for k in result["social_links"]:
        result["social_links"][k] = list(set(result["social_links"][k]))
    
    return result

# ==============================
# 3. ZAUBACORP SCRAPER (ENHANCED)
# ==============================

def clean_company_name_for_search(name):
    """Clean company name for ZaubaCorp search."""
    words = [w for w in name.split() if w.lower() not in 
             ["private", "pvt", "ltd", "limited", "inc", "llp", "corp", "company"]]
    cleaned = " ".join(words).strip()
    print(f"[INFO] Cleaned company name for ZaubaCorp search: {cleaned}")
    return cleaned

def is_company_name_match(found, search):
    """Check if found company name matches search query."""
    f, s = found.lower(), search.lower()
    for w in ["private", "pvt", "ltd", "limited", "inc", "corp"]:
        f = f.replace(w, "")
        s = s.replace(w, "")
    return len(set(f.split()) & set(s.split())) / len(set(s.split())) > 0.6

def extract_zauba_company_details(soup):
    """Enhanced ZaubaCorp data extraction with director and founding year info."""
    details = {
        "cin_number": None,
        "email": None,
        "registered_address": None,
        "founded_year": None,
        "directors": [],
        "other_details": {}
    }

    text = soup.get_text(separator=" ")

    # Extract CIN number
    cin = re.search(r"CIN\s*[:\-]?\s*([A-Z0-9]+)", text)
    if cin:
        details["cin_number"] = cin.group(1)

    # Extract email with improved pattern matching
    email_match = re.search(
        r"Email\s*(?:Address)?\s*[-–—:]*\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        text,
        re.IGNORECASE
    )
    if email_match:
        email = email_match.group(1).strip()
        email = re.split(r"[\s\.;,]", email)[0]  # Remove trailing characters
        details["email"] = email

    # Extract Registered Address
    addr = re.search(
        r"Registered Address[:\-]?\s*(?:of\s+[A-Za-z0-9\s\.,\-&]+?\s+is\s+)?(.+?)(?=Description|Email|CIN|Status|$)",
        text, re.IGNORECASE | re.DOTALL
    )
    if addr:
        raw_address = re.sub(r"\s+", " ", addr.group(1)).strip()
        cleaned_address = re.sub(r"\b(Current|Active|Present)\b\.?", "", raw_address, flags=re.IGNORECASE).strip()
        details["registered_address"] = cleaned_address

    # Extract directors information
    directors_match = re.search(
        r"Directors?\s+of\s+.*?\s+are\s+([A-Za-z\s\.,&]+?)(?:\.|$)",
        text,
        re.IGNORECASE
    )
    if directors_match:
        directors_text = directors_match.group(1).strip()
        directors_raw = re.split(r",| and ", directors_text, flags=re.IGNORECASE)
        directors = []
        for d in directors_raw:
            d = d.strip()
            # Clean up director names
            d = re.sub(
                r"\b(Pvt|Private|Ltd|Limited|Inc|Llp|Solutions?|It|Company|Corporation|Enterprises?)\b.*",
                "",
                d,
                flags=re.IGNORECASE
            )
            d = re.sub(r"\s{2,}", " ", d)
            d = re.sub(r"[^\w\s]", "", d)
            d = d.strip().title()
            
            # Remove duplicate words
            words = d.split()
            deduped = []
            for w in words:
                if not deduped or deduped[-1].lower() != w.lower():
                    deduped.append(w)
            d = " ".join(deduped)

            if len(d) > 1:
                directors.append(d)
        details["directors"] = directors

    # Extract company details from table
    table = soup.find("table", class_=re.compile("table-striped"))
    if table:
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if len(cells) >= 2 and cells[0] != "Activity":
                details["other_details"][cells[0]] = cells[1]
        # Extract founding year from incorporation date
        if "Date of Incorporation" in details["other_details"]:
            details["founded_year"] = details["other_details"]["Date of Incorporation"]

    return details

def search_zauba_corp(company_name):
    """Enhanced ZaubaCorp search with better matching."""
    results = []
    cleaned_name = clean_company_name_for_search(company_name)
    search_url = f"https://www.zaubacorp.com/companysearchresults/{cleaned_name.replace(' ', '%20')}"
    print(f"[INFO] Searching ZaubaCorp: {search_url}")
    
    try:
        resp = safe_request(get_scraper_api_url(search_url))
        soup = BeautifulSoup(resp.text, "html.parser")
        table = soup.find("table")
        
        if not table:
            print("[WARN] No table found in ZaubaCorp.")
            return results

        for row in table.find_all("tr")[1:]:
            cols = row.find_all("td")
            if len(cols) < 2:
                continue
            link = cols[1].find("a")
            if link and is_company_name_match(link.get_text(strip=True), company_name):
                href = link["href"]
                print(f"[INFO] Opening company via ScraperAPI: {href}")
                det_resp = safe_request(get_scraper_api_url(href))
                det_soup = BeautifulSoup(det_resp.text, "html.parser")
                detail = extract_zauba_company_details(det_soup)
                detail["company_name"] = link.get_text(strip=True)
                results.append(detail)
                break
    except Exception as e:
        print(f"[ERROR] ZaubaCorp ScraperAPI failed: {e}")
    
    return results

# ==============================
# 4. MASTER FUNCTION (ENHANCED)
# ==============================

def get_comprehensive_company_data(company_name):
    """Enhanced master function with improved data extraction."""
    print(f"\n[START] Searching data for: {company_name}")
    start = time.time()
    
    # Step 1: Search in ZaubaCorp first
    zauba_data = search_zauba_corp(company_name)
 
    # If ZaubaCorp found something, use that company name for Google search
    official_company_name = company_name
    if zauba_data and "company_name" in zauba_data[0]:
        official_company_name = zauba_data[0]["company_name"]
        print(f"[INFO] Using official company name from ZaubaCorp: {official_company_name}")
 
    # Step 2: Search Google using ZaubaCorp’s company name to get the official website
    website = find_official_website(official_company_name)
 
    # Step 3: Scrape data from that official website
    website_data = extract_from_official_website(website) if website else {}
    
    print(f"[COMPLETE] Took {time.time() - start:.2f} sec")

    result = {
        "company": company_name,
        "official_website": website,
        "website_data": website_data,
        "zauba_results": zauba_data
    }

    return result

# ==============================
# DJANGO VIEWS (UPDATED WITH ENHANCED DATA PROCESSING)
# ==============================

def execute_company_search(company_query_pk):
    """
    Enhanced core scraping function using improved demo.py approach with database saving.
    """
    time.sleep(2)
    logger = DebugLogger(company_query_pk)
    cq = get_object_or_404(CompanyQuery, pk=company_query_pk)
    cq.company_query_status = "running"
    cq.save()

    logger.log_text(f"--- Starting comprehensive search for: '{cq.company_query_query_text}' ---")
    
    try:
        comprehensive_data = get_comprehensive_company_data(cq.company_query_query_text)
        
        website_data = comprehensive_data.get('website_data', {})
        zauba_results = comprehensive_data.get('zauba_results', [])
        official_website = comprehensive_data.get('official_website')
        
        # Set a default discovered name
        cq.company_query_discovered_name = cq.company_query_query_text
        
        if zauba_results:
            logger.log_text(f"Found {len(zauba_results)} ZaubaCorp results")
            for zauba_data in zauba_results:
                
                if zauba_data.get('company_name'):
                    cq.company_query_discovered_name = zauba_data['company_name']
                    logger.log_text(f"Found discovered name: {cq.company_query_discovered_name}")

                if zauba_data.get('directors'):
                    directors_list = zauba_data['directors']
                    cq.company_query_founder_name = ", ".join(directors_list)
                    logger.log_text(f"Found directors/founders: {cq.company_query_founder_name}")
                
                founded_year = zauba_data.get('founded_year')
                if founded_year:
                    cq.company_query_founded_year = founded_year
                    logger.log_text(f"Found founded year: {founded_year}")
                
                zauba_url = f"https://www.zaubacorp.com/company/{zauba_data.get('cin_number', 'unknown')}"
                site, created = ExtractedSite.objects.get_or_create(
                    extracted_site_company_query=cq,
                    extracted_site_url=zauba_url,
                    defaults={'extracted_site_is_official': False}
                )
                
                registration_numbers = []
                if zauba_data.get('cin_number'):
                    registration_numbers.append(zauba_data['cin_number'])
                
                addresses = []
                if zauba_data.get('registered_address'):
                    addresses.append(zauba_data['registered_address'])
                
                emails = []
                if zauba_data.get('email'):
                    emails.append(zauba_data['email'])

                other_details_json = json.dumps(zauba_data.get('other_details', {}))
                
                contact_info, created = ContactInfo.objects.get_or_create(
                    contact_info_site=site,
                    defaults={
                        'contact_info_emails': ",".join(emails),
                        'contact_info_phones': "",
                        'contact_info_addresses': " || ".join(addresses),
                        'contact_info_social_links': "{}",
                        'contact_info_registration_numbers': ",".join(registration_numbers),
                        'contact_info_other_details': other_details_json
                    }
                )
                if not created:
                    contact_info.contact_info_emails = ",".join(emails)
                    contact_info.contact_info_addresses = " || ".join(addresses)
                    contact_info.contact_info_registration_numbers = ",".join(registration_numbers)
                    contact_info.contact_info_other_details = other_details_json
                    contact_info.save()
                
                break
        
        cq.save()
        
        if official_website:
            logger.log_text(f"Official website found: {official_website}")
            site, created = ExtractedSite.objects.get_or_create(
                extracted_site_company_query=cq, 
                extracted_site_url=official_website,
                defaults={'extracted_site_is_official': True}
            )
            if not created:
                site.extracted_site_is_official = True
                site.save()
            
            if website_data:
                contact_info, created = ContactInfo.objects.get_or_create(
                    contact_info_site=site,
                    defaults={
                        'contact_info_emails': ",".join(website_data.get('emails', [])),
                        'contact_info_phones': ",".join(website_data.get('phones', [])),
                        'contact_info_addresses': " || ".join(website_data.get('addresses', [])),
                        'contact_info_social_links': json.dumps(website_data.get('social_links', {})),
                        'contact_info_registration_numbers': ""
                    }
                )
                if not created:
                    contact_info.contact_info_emails = ",".join(website_data.get('emails', []))
                    contact_info.contact_info_phones = ",".join(website_data.get('phones', []))
                    contact_info.contact_info_addresses = " || ".join(website_data.get('addresses', []))
                    contact_info.contact_info_social_links = json.dumps(website_data.get('social_links', {}))
                    contact_info.save()
        
        cq.company_query_status = "done"
        cq.save()
        logger.log_text("--- Search completed successfully ---")
        
    except Exception as e:
        tb_str = traceback.format_exc()
        logger.log_text(f"--- FATAL ERROR ---\n{tb_str}")
        print(f"[FATAL ERROR] for PK {cq.pk}: {tb_str}")
        cq.company_query_status = "failed"
        cq.save()

def search_status_view(request, pk):
    """Displays loading page and redirects upon completion."""
    try:
        query = CompanyQuery.objects.get(pk=pk)
    except CompanyQuery.DoesNotExist:
        return HttpResponse("Search query not found.", status=404)

    if query.company_query_status in ['done', 'failed']:
        return redirect('result', pk=query.pk)

    return render(request, 'google_company_extractor/loading.html', {'query': query})

def run_bulk_search_in_background(job_pk):
    """Processes bulk search job using enhanced scraping."""
    job = BulkSearchJob.objects.get(pk=job_pk)
    job.bulk_search_job_status = "running"
    job.save()
 
    queries_to_process = job.queries.filter(company_query_status="pending")
    for cq in queries_to_process:
        print(f"[BULK] Processing: {cq.company_query_query_text}")
        execute_company_search(cq.pk)
        print(f"[BULK] Finished: {cq.company_query_query_text}")
 
    job.bulk_search_job_status = "done"
    job.save()
    print(f"[BULK] Job {job.pk} finished.")

def bulk_search_view(request):
    """Handles bulk search file upload."""
    if request.method == 'POST':
        form = BulkCompanySearchForm(request.POST, request.FILES)
        if form.is_valid():
            max_results = form.cleaned_data['max_results_bulk']
            uploaded_file = form.cleaned_data['company_file']
            company_list = []
            
            try:
                if uploaded_file.name.endswith('.csv'):
                    decoded_file = uploaded_file.read().decode('utf-8')
                    csv_reader = csv.reader(StringIO(decoded_file))
                    for row in csv_reader:
                        if row and row[0].strip():
                            company_list.append(row[0].strip())
                elif uploaded_file.name.endswith('.xlsx'):
                    workbook = openpyxl.load_workbook(uploaded_file)
                    sheet = workbook.active
                    for row in sheet.iter_rows(values_only=True):
                        if row and row[0] and str(row[0]).strip():
                            company_list.append(str(row[0]).strip())
            except Exception as e:
                print(f"Error reading uploaded file: {e}")
                form.add_error('company_file', 'Could not read the uploaded file. Please check the format.')
                recent_jobs = BulkSearchJob.objects.order_by('-bulk_search_job_created_at')[:10]
                return render(request, 'google_company_extractor/results.html', {'form': form, 'recent_jobs': recent_jobs})

            if not company_list:
                form.add_error('company_file', 'File is empty or does not contain any company names in the first column.')
                recent_jobs = BulkSearchJob.objects.order_by('-bulk_search_job_created_at')[:10]
                return render(request, 'google_company_extractor/results.html', {'form': form, 'recent_jobs': recent_jobs})

            job = BulkSearchJob.objects.create(bulk_search_job_status="pending")
            for name in company_list:
                CompanyQuery.objects.create(
                    company_query_query_text=name,
                    company_query_bulk_job=job,
                    company_query_max_results=max_results
                )
           
            thread = threading.Thread(target=run_bulk_search_in_background, args=(job.pk,))
            thread.daemon = True
            thread.start()
           
            return redirect('bulk_status', job_pk=job.pk)
    else:
        form = BulkCompanySearchForm()
       
    recent_jobs = BulkSearchJob.objects.order_by('-bulk_search_job_created_at')[:10]
    return render(request, 'google_company_extractor/results.html', {'form': form, 'recent_jobs': recent_jobs})

def bulk_status_view(request, job_pk):
    """Displays bulk search progress."""
    job = BulkSearchJob.objects.get(pk=job_pk)
    queries = job.queries.all().order_by('company_query_created_at')
   
    total = queries.count()
    completed = queries.exclude(company_query_status__in=['pending', 'running']).count()
    progress = int((completed / total * 100)) if total > 0 else 0
 
    return render(request, 'google_company_extractor/company_batch_detail.html', {
        'job': job,
        'queries': queries,
        'progress': progress,
        'total_queries': total,
        'completed_queries': completed,
    })

def result_view(request, pk):
    """Displays enhanced results with new data fields including founders."""
    def get_social_handle(url):
        if not isinstance(url, str): return ""
        try:
            path_parts = url.strip('/').split('/')
            return path_parts[-1] if path_parts else url
        except Exception:
            return url
 
    cq = CompanyQuery.objects.get(pk=pk)
    all_sites = cq.sites.all().order_by('-extracted_site_is_official', '-extracted_site_fetched_at') 
    official_site_instance = all_sites.filter(extracted_site_is_official=True).first()
    official_domain = None
 
    if official_site_instance:
        try:
            official_domain = tldextract.extract(official_site_instance.extracted_site_url).registered_domain
        except Exception as e:
            print(f"[ERROR] Could not extract domain from {official_site_instance.extracted_site_url}: {e}")
 
    agg = {
        'official_link': official_site_instance.extracted_site_url if official_site_instance else '',
        'emails': set(), 'phones': set(), 'addresses': set(), 'registration_numbers': set(),
        'linkedin': set(), 'twitter': set(), 'facebook': set(), 'instagram': set(), 'youtube': set(),
        'founders': cq.company_query_founder_name or 'N/A',
        'founded_year': cq.company_query_founded_year or 'N/A',
        'other_details': {} 
    }
 
    for site in all_sites:
        if 'zaubacorp.com' in site.extracted_site_url:
            contact = site.contacts.first()
            if contact and contact.contact_info_other_details:
                try:
                    agg['other_details'] = json.loads(contact.contact_info_other_details)
                except json.JSONDecodeError:
                    print(f"Could not decode other_details for site {site.id}")

        for c in site.contacts.all():
            if c.contact_info_emails: agg['emails'].update([e.strip().lower() for e in c.contact_info_emails.split(',') if e.strip()])
            if c.contact_info_phones: agg['phones'].update([re.sub(r'[^0-9+]', '', p) for p in c.contact_info_phones.split(',') if p.strip()])
            if c.contact_info_addresses and c.contact_info_addresses != 'No address available': 
                agg['addresses'].update([a.strip() for a in c.contact_info_addresses.split('||') if a.strip()])
            if c.contact_info_registration_numbers: 
                agg['registration_numbers'].update([r.strip().upper() for r in c.contact_info_registration_numbers.split(',') if r.strip()])
            if c.contact_info_social_links:
                try:
                    social_data = json.loads(c.contact_info_social_links)
                    for platform, links in social_data.items():
                        if platform in agg and links:
                            for link in links:
                                agg[platform].add((link, get_social_handle(link)))
                except json.JSONDecodeError:
                    continue

    social_platforms = {
        "linkedin": "LinkedIn", "twitter": "Twitter/X", "facebook": "Facebook",
        "instagram": "Instagram", "youtube": "YouTube"
    }
 
    agg['socials'] = []
    for platform, name in social_platforms.items():
        if agg.get(platform):
            agg['socials'].append({
                'platform_name': name,
                'links': sorted(list(agg[platform]))
            })

    for key, value in agg.items():
        if isinstance(value, set):
            agg[key] = sorted(list(value))
 
    return render(request, 'google_company_extractor/company_details.html', {
        'company_query': cq,
        'agg': agg,
        'all_sites': all_sites,
        'official_domain': official_domain
    })

def _get_aggregated_data_for_query(query):
    """Helper function for export - now includes enhanced fields."""
    all_sites = query.sites.all().order_by('-extracted_site_is_official')
    official_site = all_sites.filter(extracted_site_is_official=True).first()
 
    agg = {
        'emails': set(), 'phones': set(), 'addresses': set(), 'registration_numbers': set(),
        'linkedin': set(), 'twitter': set(), 'facebook': set(), 'instagram': set(), 'youtube': set()
    }
   
    for site in all_sites:
        for c in site.contacts.all():
            if c.contact_info_emails: agg['emails'].update([e.strip().lower() for e in c.contact_info_emails.split(',') if e.strip()])
            if c.contact_info_phones: agg['phones'].update([p.strip() for p in c.contact_info_phones.split(',') if p.strip()])
            if c.contact_info_addresses and c.contact_info_addresses != 'No address available': 
                agg['addresses'].update([a.strip() for a in c.contact_info_addresses.split('||') if a.strip()])
            if c.contact_info_registration_numbers: 
                agg['registration_numbers'].update([r.strip().upper() for r in c.contact_info_registration_numbers.split(',') if r.strip()])
            if c.contact_info_social_links:
                try:
                    social_data = json.loads(c.contact_info_social_links)
                    for platform, links in social_data.items():
                        if platform in agg and links:
                            agg[platform].update(links)
                except json.JSONDecodeError:
                    continue
   
    for key, value in agg.items():
        agg[key] = ", ".join(sorted(list(value)))
 
    agg['official_link'] = official_site.extracted_site_url if official_site else "N/A"
    agg['founded_year'] = query.company_query_founded_year or "N/A"
    agg['founders'] = query.company_query_founder_name or "N/A"
    
    return agg

def download_csv_view(request, job_pk):
    """Download bulk results as CSV with enhanced fields including founders."""
    job = BulkSearchJob.objects.get(pk=job_pk)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="job_{job_pk}_results.csv"'
 
    writer = csv.writer(response)
    headers = [
        'Searched Company', 'Discovered Name', 'Status', 'Founders', 'Founded Year', 'Official Website',
        'Emails', 'Phones', 'Addresses', 'Registration Numbers', 'LinkedIn', 'Twitter/X',
        'Facebook', 'Instagram', 'YouTube'
    ]
    writer.writerow(headers)
 
    queries = job.queries.filter(company_query_status='done').prefetch_related('sites__contacts')
    for query in queries:
        agg_data = _get_aggregated_data_for_query(query)
        row = [
            query.company_query_query_text, 
            query.company_query_discovered_name or 'N/A', 
            query.company_query_status, 
            agg_data.get('founders', 'N/A'),
            agg_data.get('founded_year', 'N/A'),
            agg_data.get('official_link', 'N/A'), 
            agg_data.get('emails', 'N/A'),
            agg_data.get('phones', 'N/A'), 
            agg_data.get('addresses', 'N/A'),
            agg_data.get('registration_numbers', 'N/A'), 
            agg_data.get('linkedin', 'N/A'),
            agg_data.get('twitter', 'N/A'), 
            agg_data.get('facebook', 'N/A'),
            agg_data.get('instagram', 'N/A'), 
            agg_data.get('youtube', 'N/A'),
        ]
        writer.writerow(row)
 
    return response

def download_xlsx_view(request, job_pk):
    """Download bulk results as XLSX with enhanced fields including founders."""
    job = BulkSearchJob.objects.get(pk=job_pk)
   
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Job {job_pk} Results"
    headers = [
        'Searched Company', 'Discovered Name', 'Status', 'Founders', 'Founded Year', 'Official Website',
        'Emails', 'Phones', 'Addresses', 'Registration Numbers', 'LinkedIn', 'Twitter/X',
        'Facebook', 'Instagram', 'YouTube'
    ]
    ws.append(headers)
 
    queries = job.queries.filter(company_query_status='done').prefetch_related('sites__contacts')
    for query in queries:
        agg_data = _get_aggregated_data_for_query(query)
        row = [
            query.company_query_query_text, 
            query.company_query_discovered_name or 'N/A', 
            query.company_query_status, 
            agg_data.get('founders', 'N/A'),
            agg_data.get('founded_year', 'N/A'),
            agg_data.get('official_link', 'N/A'), 
            agg_data.get('emails', 'N/A'),
            agg_data.get('phones', 'N/A'), 
            agg_data.get('addresses', 'N/A'),
            agg_data.get('registration_numbers', 'N/A'), 
            agg_data.get('linkedin', 'N/A'),
            agg_data.get('twitter', 'N/A'), 
            agg_data.get('facebook', 'N/A'),
            agg_data.get('instagram', 'N/A'), 
            agg_data.get('youtube', 'N/A'),
        ]
        ws.append(row)
   
    virtual_workbook = BytesIO()
    wb.save(virtual_workbook)
    virtual_workbook.seek(0)
 
    response = HttpResponse(
        virtual_workbook.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    filename = f"bulk_job_{job_pk}_results.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    return response

def download_single_csv_view(request, pk):
    """Download single result as CSV with enhanced fields including founders."""
    try:
        query = CompanyQuery.objects.get(pk=pk)
    except CompanyQuery.DoesNotExist:
        return HttpResponse("Search result not found.", status=404)

    response = HttpResponse(content_type='text/csv')
    filename = f"{query.company_query_query_text.replace(' ', '_')}_result.csv"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    
    headers = [
        'Searched Company', 'Discovered Name', 'Status', 'Founders', 'Founded Year', 'Official Website',
        'Emails', 'Phones', 'Addresses', 'Registration Numbers', 'LinkedIn', 'Twitter/X',
        'Facebook', 'Instagram', 'YouTube'
    ]
    writer.writerow(headers)

    agg_data = _get_aggregated_data_for_query(query)
    
    row = [
        query.company_query_query_text, 
        query.company_query_discovered_name or 'N/A', 
        query.company_query_status, 
        agg_data.get('founders', 'N/A'),
        agg_data.get('founded_year', 'N/A'),
        agg_data.get('official_link', 'N/A'), 
        agg_data.get('emails', 'N/A'),
        agg_data.get('phones', 'N/A'), 
        agg_data.get('addresses', 'N/A'),
        agg_data.get('registration_numbers', 'N/A'), 
        agg_data.get('linkedin', 'N/A'),
        agg_data.get('twitter', 'N/A'), 
        agg_data.get('facebook', 'N/A'),
        agg_data.get('instagram', 'N/A'), 
        agg_data.get('youtube', 'N/A'),
    ]
    writer.writerow(row)

    return response

def download_single_xlsx_view(request, pk):
    """Download single result as XLSX with enhanced fields including founders."""
    try:
        query = CompanyQuery.objects.get(pk=pk)
    except CompanyQuery.DoesNotExist:
        return HttpResponse("Search result not found.", status=404)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = query.company_query_query_text[:30]

    headers = [
        'Searched Company', 'Discovered Name', 'Status', 'Founders', 'Founded Year', 'Official Website',
        'Emails', 'Phones', 'Addresses', 'Registration Numbers', 'LinkedIn', 'Twitter/X',
        'Facebook', 'Instagram', 'YouTube'
    ]
    ws.append(headers)

    agg_data = _get_aggregated_data_for_query(query)
    
    row = [
        query.company_query_query_text,
        query.company_query_discovered_name or 'N/A',
        query.company_query_status,
        agg_data.get('founders', 'N/A'),
        agg_data.get('founded_year', 'N/A'),
        agg_data.get('official_link', 'N/A'),
        agg_data.get('emails', 'N/A'),
        agg_data.get('phones', 'N/A'),
        agg_data.get('addresses', 'N/A'),
        agg_data.get('registration_numbers', 'N/A'),
        agg_data.get('linkedin', 'N/A'),
        agg_data.get('twitter', 'N/A'),
        agg_data.get('facebook', 'N/A'),
        agg_data.get('instagram', 'N/A'),
        agg_data.get('youtube', 'N/A'),
    ]
    ws.append(row)

    virtual_workbook = BytesIO()
    wb.save(virtual_workbook)
    virtual_workbook.seek(0)

    response = HttpResponse(
        virtual_workbook.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    filename = f"{query.company_query_query_text.replace(' ', '_')}_result.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    return response

def company_extractor_results(request):
    """Company extractor results page."""
    return render(request, 'google_company_extractor/results.html')