import re
import json
from django.shortcuts import render, redirect
from .forms import CompanySearchForm
from .models import CompanyQuery, ExtractedSite, ContactInfo
from .utils import search_company_urls, analyze_site,fetch_html_enhanced, extract_company_details_from_search, discover_internal_links
import tldextract
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager



def find_official_website(urls, company_name):
    name_keywords = [word for word in re.split(r'\s|,', company_name.lower()) if len(word) > 2]
    if not name_keywords: return None
    banned_domains = ['linkedin.com', 'twitter.com', 'facebook.com', 'youtube.com', 'instagram.com', 'zaubacorp.com', 'glassdoor.com', 'ambitionbox.com', 'moneycontrol.com', 'economictimes.indiatimes.com', 'wikipedia.org', 'indiamart.com', 'justdial.com']
    for url in urls:
        try:
            ext = tldextract.extract(url)
            if ext.registered_domain in banned_domains: continue
            if name_keywords[0] in ext.domain:
                print(f"[SUCCESS] Found a strong match: {url}")
                return url
        except Exception: continue
    for url in urls:
         if any(key in url.lower() for key in name_keywords):
              ext = tldextract.extract(url)
              if ext.registered_domain not in banned_domains:
                  print(f"[INFO] Found a weaker match: {url}")
                  return url
    return None

def discover_true_company_name(html):
    if not html: return None
    soup = BeautifulSoup(html, 'html.parser')
    footer = soup.find('footer')
    if footer:
        lines = footer.get_text(separator='\n').splitlines()
        for line in lines:
            if re.search(r'©|copyright|\b(202\d)\b', line.lower()):
                clean_name = re.sub(r'(?i)©|copyright|\b(20\d{2})\b|all rights reserved|\.', '', line).strip()
                if len(clean_name) > 4 and 'designed by' not in clean_name.lower(): return clean_name
    if soup.title and soup.title.string:
        title_parts = re.split(r' \| | - | – |:', soup.title.string)
        clean_name = title_parts[0].strip()
        if len(clean_name) > 4 and 'home' not in clean_name.lower(): return clean_name
    return None


def search_view(request):
    if request.method == 'POST':
        form = CompanySearchForm(request.POST)
        if form.is_valid():
            q = form.cleaned_data['company_name'].strip()
            max_results = form.cleaned_data['max_results']
            cq = CompanyQuery.objects.create(query_text=q, status="running")
           
            driver = None
            try:
                options = webdriver.ChromeOptions()
                options.add_argument('--headless')
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-dev-shm-usage')
                options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
                driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
                print("[INFO] Selenium WebDriver started in headless mode.")

                all_urls = search_company_urls(q, max_results=max_results)
                if not all_urls:
                    print("[ERROR] No URLs found."); cq.status = "done"; cq.save()
                    return render(request, 'extractor/result.html', {'company_query': cq, 'no_results': True})

                official_site_url = find_official_website(all_urls, q)
                print(f"[INFO] Official site identified: {official_site_url}")
                
                official_domain = None
                if official_site_url:
                    official_domain = tldextract.extract(official_site_url).registered_domain

                company_name_to_use = q
                if official_site_url:
                    official_site_html = fetch_html_enhanced(driver, official_site_url)
                    discovered_name = discover_true_company_name(official_site_html)
                    if discovered_name:
                        print(f"[SUCCESS] Discovered true company name: '{discovered_name}'")
                        company_name_to_use = discovered_name
                    else:
                        print("[WARNING] Could not discover full name, using original query.")
                
                print(f"[INFO] Fetching additional details for {company_name_to_use}...")
                extra_details = extract_company_details_from_search(company_name_to_use)
                cq.founder_name = extra_details.get('founder_name')
                cq.founded_year = extra_details.get('founded_year')
                cq.revenue = extra_details.get('revenue')
                cq.save()
                print(f"[INFO] Found extra details: {extra_details}")

                urls_to_scan = set()
                visited_urls = set()
                max_pages_to_scan = 15 

                if official_site_url:
                    urls_to_scan.add(official_site_url)
                
                banned_domains_for_scan = ['linkedin.com', 'facebook.com', 'twitter.com', 'youtube.com', 'instagram.com', 'zaubacorp.com', 'indiamart.com', 'justdial.com', 'wikipedia.org']
                filtered_urls = [u for u in all_urls if tldextract.extract(u).registered_domain not in banned_domains_for_scan]
                urls_to_scan.update(filtered_urls[:10])
                
                while urls_to_scan and len(visited_urls) < max_pages_to_scan:
                    u = urls_to_scan.pop()
                    if u in visited_urls:
                        continue
                    
                    print(f"---[{len(visited_urls) + 1}/{max_pages_to_scan}] Analyzing site: {u} ---")
                    visited_urls.add(u)

                    data = analyze_site(driver, u, company_name_to_use)
                    if not data: continue
                   
                    site, created = ExtractedSite.objects.get_or_create(company_query=cq, url=u)
                    if official_site_url and u == official_site_url: site.is_official = True
                    site.title = data.get('title') or ''; site.save()

                    has_contact_info = any([data.get('emails'), data.get('phones'), data.get('social_links'), data.get('addresses') != ['No address available'], data.get('registration_numbers')])
                    if has_contact_info:
                        ContactInfo.objects.update_or_create(
                            site=site,
                            defaults={
                                'emails': ",".join(data.get('emails', [])),
                                'phones': ",".join(data.get('phones', [])),
                                'addresses': " || ".join(data.get('addresses', [])),
                                'social_links': json.dumps(data.get('social_links', {})),
                                'registration_numbers': ",".join(data.get('registration_numbers', []))
                            }
                        )
                        print(f"--- Saved/Updated contact data for {u} ---")
                    else:
                        print(f"[INFO] No significant contact info found in {u}, but saved the site URL.")
                    
                    current_domain = tldextract.extract(u).registered_domain
                    if official_domain and current_domain == official_domain:
                        internal_links = discover_internal_links(driver, u)
                        new_links = internal_links - visited_urls
                        urls_to_scan.update(new_links)
                        if new_links:
                             print(f"[DEEP SEARCH] Found {len(new_links)} new internal links to scan from {u}")


                cq.status = "done"; cq.save()
                return redirect('extractor:result', pk=cq.pk)

            except Exception as e:
                print(f"[FATAL ERROR] An error occurred in search_view: {e}")
                cq.status = "failed"; cq.save()
                return render(request, 'extractor/search.html', {'form': form, 'error': str(e)})
           
            finally:
                if driver:
                    driver.quit()
                    print("[INFO] Selenium WebDriver closed.")
    else:
        form = CompanySearchForm()
        recent_queries = CompanyQuery.objects.filter(status="done").order_by('-created_at')[:20]
        return render(request, 'extractor/search.html', {'form': form, 'recent_queries': recent_queries})

def result_view(request, pk):
    def get_social_handle(url):
        if not isinstance(url, str): return ""
        try:
            path_parts = url.strip('/').split('/')
            return path_parts[-1] if path_parts else url
        except Exception:
            return url

    cq = CompanyQuery.objects.get(pk=pk)
    all_sites = cq.sites.all().order_by('-is_official', '-fetched_at')
    official_site_instance = all_sites.filter(is_official=True).first()
    official_domain = None

    if official_site_instance:
        try:
            official_domain = tldextract.extract(official_site_instance.url).registered_domain
        except Exception as e:
            print(f"[ERROR] Could not extract domain from {official_site_instance.url}: {e}")

    agg = {
        'official_link': official_site_instance.url if official_site_instance else '',
        'emails': set(), 'phones': set(), 'addresses': set(), 'registration_numbers': set(),
        'linkedin': set(), 'twitter': set(), 'facebook': set(), 'instagram': set(), 'youtube': set()
    }

    official_domain_sites = [s for s in all_sites if official_domain and tldextract.extract(s.url).registered_domain == official_domain]
    for site in official_domain_sites:
        for c in site.contacts.all():
            if c.emails: agg['emails'].update([e.strip().lower() for e in c.emails.split(',') if e.strip()])
            if c.phones: agg['phones'].update([re.sub(r'[^0-9+]', '', p) for p in c.phones.split(',') if p.strip()])
            if c.addresses and c.addresses != 'No address available': agg['addresses'].update([a.strip() for a in c.addresses.split('||') if a.strip()])
            if c.registration_numbers: agg['registration_numbers'].update([r.strip().upper() for r in c.registration_numbers.split(',') if r.strip()])
            if c.social_links:
                try:
                    social_data = json.loads(c.social_links)
                    for platform, links in social_data.items():
                        if platform in agg and links:
                            for link in links:
                                agg[platform].add((link, get_social_handle(link)))
                except json.JSONDecodeError:
                    continue

    third_party_sites = [s for s in all_sites if not official_domain or tldextract.extract(s.url).registered_domain != official_domain]
    per_site_diffs = []
    for site in third_party_sites:
        site_diff = {'title': site.title or site.url, 'url': site.url, 'contacts': {}}
        has_diff = False
        for contact in site.contacts.all():
            diffs = {}
            diffs['emails'] = set([e.strip().lower() for e in contact.emails.split(',') if e.strip()]) - agg['emails']
            diffs['phones'] = set([re.sub(r'[^0-9+]', '', p) for p in contact.phones.split(',') if p.strip()]) - agg['phones']
            diffs['addresses'] = set([a.strip() for a in contact.addresses.split('||') if a.strip() and a != 'No address available']) - agg['addresses']
            diffs['registration_numbers'] = set([r.strip().upper() for r in contact.registration_numbers.split(',') if r.strip()]) - agg['registration_numbers']
            
            if contact.social_links:
                try:
                    site_social_data = json.loads(contact.social_links)
                    for platform, links in site_social_data.items():
                        if platform in agg and links:
                            agg_urls = {item[0] for item in agg[platform]}
                            diff_links = set(links) - agg_urls
                            if diff_links:
                                diffs[platform] = [(link, get_social_handle(link)) for link in diff_links]
                except json.JSONDecodeError:
                    continue

            for key, value in diffs.items():
                if value:
                    site_diff['contacts'][key] = list(value)
                    has_diff = True

        if has_diff:
            per_site_diffs.append(site_diff)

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

    for site_diff in per_site_diffs:
        site_diff['contacts']['socials'] = []
        for platform, name in social_platforms.items():
            if site_diff['contacts'].get(platform):
                site_diff['contacts']['socials'].append({
                    'platform_name': name,
                    'links': sorted(list(site_diff['contacts'][platform]))
                })

    for key, value in agg.items():
        if isinstance(value, set):
            agg[key] = sorted(list(value))

    return render(request, 'extractor/result.html', {
        'company_query': cq,
        'agg': agg,
        'per_site_diffs': per_site_diffs,
        'official_domain': official_domain
    })