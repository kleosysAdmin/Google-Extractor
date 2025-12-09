import os
import re
import random
import phonenumbers
from urllib.parse import urljoin, parse_qs, urlparse
from dotenv import load_dotenv
from bs4 import BeautifulSoup
import requests
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from django.conf import settings

load_dotenv()

API_KEY = settings.SCRAPER_API_KEY

# List of user agents to rotate through
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36'
]

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', re.I)

# --- The list of domains to exclude  ---
LISTING_URLS = {
    "Justdial": "justdial.com",
    "Sulekha": "sulekha.com",
    "IndiaMART": "indiamart.com",
    "TradeIndia": "tradeindia.com",
    "Yellowpages.com": "yellowpages.com",
    "Yell (UK)": "yell.com",
    "Hibu": "hibu.com",
    "Thomson Local": "thomsonlocal.com",
    "192.com": "192.com",
    "Locallife": "locallife.co.uk",
    "Manta": "manta.com",
    "Foursquare": "foursquare.com",
    "Kompass": "kompass.com",
    "BBB": "bbb.org",
    "Trustpilot": "trustpilot.com",
    "Brownbook": "brownbook.net",
    "Tuugo": "tuugo.com",
    "Cylex": "cylex.com",
    "OLX": "olx.com",
    "Hotfrog": "hotfrog.com",
    "Clutch": "clutch.co",
    "G2": "g2.com",
    "AngelList": "angel.co",
    "ZoomInfo": "zoominfo.com",
    "Europages": "europages.com",
    "ExportersIndia": "exportersindia.com",
    "GlobalSources": "globalsources.com",
    "Alibaba": "alibaba.com",
    "Infobel": "infobel.com",
    "Yalwa": "yalwa.com",
    "TradeFord": "tradeford.com",
    "Jasmine Directory": "jasminedirectory.com",
    "B2BMAP": "b2bmap.com",
    "Guia Senior": "guiasenior.com"
}
EXCLUDED_DOMAINS = set(LISTING_URLS.values())


def google_search_scrape(query, num_results=100):
    print(f"Starting Google search for '{query}'...")
    
    results_found = []
    urls_seen = set()
    start_index = 0
    page_number = 1

    SELECTORS = [
        "div.yuRUbf a",
        "div.g a",
        "a[jsname='UWckNb']"
    ]

    while len(results_found) < num_results:
        if start_index > 100:
            print("Reached search depth limit. Stopping.")
            break

        google_url = f"https://www.google.com/search?q={query}&start={start_index}"
        
        html_content = None
        # First, try with ScraperAPI
        try:
            scraperapi_url = f'http://api.scraperapi.com?api_key={API_KEY}&url={google_url}'
            print(f"Requesting page: {page_number} via ScraperAPI...")
            response = requests.get(scraperapi_url, timeout=60)
            response.raise_for_status()
            html_content = response.text
        except requests.exceptions.RequestException as e:
            print(f"ScraperAPI request failed: {e}. Trying with Selenium...")
            # If ScraperAPI fails, try with Selenium
            html_content = fetch_html_with_selenium(google_url)

        if not html_content:
            print("Both ScraperAPI and Selenium failed. Stopping search.")
            break

        soup = BeautifulSoup(html_content, 'lxml')
        
        link_elements = []
        for selector in SELECTORS:
            link_elements = soup.select(selector)
            if link_elements:
                print(f"Successfully found links using selector: '{selector}'")
                break
        
        if not link_elements:
            print("No search result links found on this page. Assuming end of results.")
            break

        for rank_on_page, link in enumerate(link_elements, 1):
            url = link.get('href')
            if url and url.startswith("http"):
                if "/url?q=" in url:
                    url = parse_qs(urlparse(url).query).get('q', [url])[0]
                
                try:
                    domain = urlparse(url).netloc
                    if any(excluded in domain for excluded in EXCLUDED_DOMAINS):
                        print(f"Skipping excluded domain: {url}")
                        continue
                except Exception as e:
                    print(f"Could not parse domain from URL {url}: {e}")
                    continue
                
                if not url.startswith("https://www.google.com/search?q=") and url not in urls_seen:
                    results_found.append({
                        'url': url,
                        'page_number': page_number,
                        'rank_on_page': rank_on_page
                    })
                    urls_seen.add(url)
        
        start_index += 10
        page_number += 1
        time.sleep(random.uniform(2, 4))

    print(f"Google search scrape finished. Found {len(results_found)} unique results.")
    return results_found[:num_results]


def fetch_html(url):
    # This function is correct and remains unchanged.
    print(f"Fetching {url} via ScraperAPI...")
    
    scraperapi_url = f'http://api.scraperapi.com?api_key={API_KEY}&url={url}'
    
    try:
        response = requests.get(scraperapi_url, timeout=60)
        response.raise_for_status()
        return response.text
    except requests.exceptions.RequestException as e:
        print(f"Fetch failed for {url} via ScraperAPI: {e}")
        return ''


# --- COMPLETELY REWRITTEN AND IMPROVED COMPANY NAME EXTRACTION LOGIC ---

# --- IMPROVED COMPANY NAME EXTRACTION LOGIC ---

def _extract_company_name(soup, title, base_url):
    """
    Extracts the company name using a multi-step process for better accuracy.
    Removes common copyright phrases and keeps only the clean company name.
    """
    # --- Method 1: Search Footer for Copyright Notice ---
    footer_selectors = ['footer', 'div[class*="footer"]', 'div[id*="footer"]', 'div[role="contentinfo"]']
    footer = None
    for selector in footer_selectors:
        footer = soup.select_one(selector)
        if footer:
            break
            
    if footer:
        # Search for copyright text within the footer
        copyright_text = footer.find(string=re.compile(r'©|copyright', re.I))
        if copyright_text:
            # Clean the text to get the name - IMPROVED CLEANING
            name = _clean_company_name(str(copyright_text))
            if len(name) > 2 and len(name) < 100:
                print(f"Found name via copyright: '{name}'")
                return name

    # --- Method 2: Check meta tags for company name ---
    meta_selectors = [
        'meta[name="company"]',
        'meta[property="og:site_name"]',
        'meta[name="application-name"]',
        'meta[name="apple-mobile-web-app-title"]'
    ]
    
    for selector in meta_selectors:
        meta_tag = soup.select_one(selector)
        if meta_tag and meta_tag.get('content'):
            name = _clean_company_name(meta_tag.get('content'))
            if len(name) > 2 and len(name) < 100:
                print(f"Found name via meta tag: '{name}'")
                return name

    # --- Method 3: Check for organization schema ---
    schema_selectors = [
        '[itemtype*="Organization"]',
        '[itemtype*="organization"]',
        '.organization',
        '[class*="organization"]'
    ]
    
    for selector in schema_selectors:
        org_elements = soup.select(selector)
        for org in org_elements:
            # Try to find name in schema
            name_selectors = [
                '[itemprop="name"]',
                '.org-name',
                '.organization-name',
                '[class*="org-name"]'
            ]
            for name_selector in name_selectors:
                name_element = org.select_one(name_selector)
                if name_element and name_element.get_text(strip=True):
                    name = _clean_company_name(name_element.get_text(strip=True))
                    if len(name) > 2 and len(name) < 100:
                        print(f"Found name via schema: '{name}'")
                        return name

    # --- Method 4: Check header/logo for company name ---
    header_selectors = [
        'header',
        '.header',
        '#header',
        '.logo',
        '.site-logo',
        '.brand',
        '.site-title',
        '.company-name'
    ]
    
    for selector in header_selectors:
        element = soup.select_one(selector)
        if element:
            # Get text from header/logo
            text = element.get_text(strip=True)
            if text and len(text) < 100:
                name = _clean_company_name(text)
                if len(name) > 2:
                    print(f"Found name via header/logo: '{name}'")
                    return name

    # --- Method 5: Fallback to Page Title ---
    if title:
        # Clean title by removing common prefixes/suffixes
        cleaned_title = _clean_company_name(title)
        if len(cleaned_title) > 2 and len(cleaned_title) < 100:
            print(f"Found name via title tag: '{cleaned_title}'")
            return cleaned_title

    # --- Method 6: Final Fallback to Domain Name ---
    if base_url:
        try:
            domain = urlparse(base_url).netloc
            # Remove www. and the top-level domain (.com, .in, etc.)
            name_from_domain = re.sub(r'^www\.', '', domain)
            name_from_domain = name_from_domain.split('.')[-2] if '.' in name_from_domain else name_from_domain
            # Capitalize and make it look nice
            name = name_from_domain.replace('-', ' ').title()
            name = _clean_company_name(name)
            if len(name) > 2:
                print(f"Found name via domain fallback: '{name}'")
                return name
        except Exception:
            pass

    return '' # Return empty if nothing is found


def _clean_company_name(raw_name):
    """
    Cleans the company name by removing common copyright phrases, 
    unnecessary text, and normalizing the format.
    """
    if not raw_name:
        return ""
    
    # Convert to string and strip whitespace
    name = str(raw_name).strip()
    
    # Remove common copyright phrases and unwanted text patterns
    patterns_to_remove = [
        # Copyright symbols and years
        r'©\s*\d{4}\s*', 
        r'copyright\s*\d{4}\s*', 
        r'©',
        r'copyright',
        r'\d{4}',
        
        # Common legal phrases
        r'all rights reserved',
        r'all rights',
        r'rights reserved',
        r'reserved',
        
        # Common footer phrases
        r'proudly created with',
        r'powered by',
        r'built with',
        r'created with',
        r'designed by',
        r'developed by',
        
        # Legal entity types (we'll keep these if they're part of the actual name)
        # r'\b(ltd|llc|inc|corp|corporation|limited|private limited|pvt ltd)\b',
        
        # Common separators and punctuation
        r'[|\-\–\:\•]',
        
        # Multiple spaces
        r'\s+'
    ]
    
    # Apply cleaning patterns
    for pattern in patterns_to_remove:
        name = re.sub(pattern, ' ', name, flags=re.IGNORECASE)
    
    # Remove extra spaces and trim
    name = re.sub(r'\s+', ' ', name).strip()
    
    # Remove common prefixes/suffixes that don't add value
    common_noise_words = [
        'home', 'about', 'contact', 'services', 'products', 
        'welcome to', 'official site of', 'official website of',
        'visit', 'explore', 'discover'
    ]
    
    for noise in common_noise_words:
        # Remove from beginning
        name = re.sub(f'^{re.escape(noise)}\\s*', '', name, flags=re.IGNORECASE)
        # Remove from end  
        name = re.sub(f'\\s*{re.escape(noise)}$', '', name, flags=re.IGNORECASE)
    
    # Final cleanup
    name = name.strip(' .,-|_')
    
    # If name is too short after cleaning, return empty
    if len(name) < 2:
        return ""
    
    # Capitalize properly (Title Case for company names)
    def title_case_company(s):
        # List of words to keep lowercase unless they're the first word
        small_words = {'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'the', 'a', 'an'}
        words = s.split()
        if not words:
            return s
        # Capitalize first word
        words[0] = words[0].capitalize()
        for i in range(1, len(words)):
            if words[i].lower() not in small_words:
                words[i] = words[i].capitalize()
        return ' '.join(words)
    
    name = title_case_company(name)
    
    return name


def extract_contacts(html, base_url=None):
    """
    Extracts contacts, title, and now uses the improved method for company name.
    --- MODIFIED TO USE THE NEW, SMARTER COMPANY NAME EXTRACTOR ---
    """
    soup = BeautifulSoup(html, 'lxml')
    text = soup.get_text(' ', strip=True)
    
    title_tag = soup.find('title')
    header = title_tag.get_text(strip=True) if title_tag else ''

    # --- NEW: Call the new, more powerful extraction function ---
    company_name = _extract_company_name(soup, header, base_url)

    emails = list(set(EMAIL_RE.findall(text)))
    phones = set()
    for match in phonenumbers.PhoneNumberMatcher(text, 'IN'):
        phones.add(phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164))
    
    social = {}
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'facebook.com' in href: social.setdefault('facebook', []).append(urljoin(base_url or '', href))
        if 'linkedin.com' in href: social.setdefault('linkedin', []).append(urljoin(base_url or '', href))
        if 'instagram.com' in href: social.setdefault('instagram', []).append(urljoin(base_url or '', href))
        if 'twitter.com' in href: social.setdefault('twitter', []).append(urljoin(base_url or '', href))
        if 'wa.me' in href or 'whatsapp' in href: social.setdefault('whatsapp', []).append(urljoin(base_url or '', href))
    
    addresses = []
    addr_tag = soup.find('address')
    if addr_tag: addresses.append(addr_tag.get_text(' ', strip=True))
    for tag in soup.find_all(['p', 'div', 'section']):
        txt = tag.get_text(' ', strip=True).lower()
        if 'address' in txt or 'contact' in txt or 'location' in txt:
            if 20 < len(txt) < 500: addresses.append(tag.get_text(' ', strip=True))
    
    return {
        'header': header,
        'company_name': company_name, # --- NOW POPULATED BY THE SMARTER FUNCTION ---
        'emails': emails,
        'phones': list(phones),
        'addresses': list(set(addresses)),
        'social': {k: list(set(v)) for k, v in social.items()}
    }



def google_search_scrape_with_pagination(query, num_results=100, existing_urls=None):
    """
    Google search scrape function that can skip existing URLs
    Returns immediately if no new results found
    """
    if existing_urls is None:
        existing_urls = set()
    
    print(f"Starting Google search for '{query}'...")
    print(f"Skipping {len(existing_urls)} existing URLs")
    
    results_found = []
    urls_seen = set(existing_urls)  # Start with existing URLs to skip
    start_index = 0
    page_number = 1
    consecutive_empty_pages = 0  # Track consecutive pages with no new results

    SELECTORS = [
        "div.yuRUbf a",
        "div.g a", 
        "a[jsname='UWckNb']"
    ]

    while len(results_found) < num_results:
        if start_index > 100:
            print("Reached search depth limit. Stopping.")
            break

        google_url = f"https://www.google.com/search?q={query}&start={start_index}&num=10&hl=en"
        
        html_content = None
        # First, try with ScraperAPI
        try:
            scraperapi_url = f'http://api.scraperapi.com?api_key={API_KEY}&url={google_url}'
            print(f"Requesting page: {page_number} via ScraperAPI...")
            response = requests.get(scraperapi_url, timeout=60)
            response.raise_for_status()
            html_content = response.text
        except requests.exceptions.RequestException as e:
            print(f"ScraperAPI request failed: {e}. Trying with Selenium...")
            # If ScraperAPI fails, try with Selenium
            html_content = fetch_html_with_selenium(google_url)

        if not html_content:
            print("Both ScraperAPI and Selenium failed. Stopping search.")
            break

        soup = BeautifulSoup(html_content, 'lxml')
        
        link_elements = []
        for selector in SELECTORS:
            link_elements = soup.select(selector)
            if link_elements:
                print(f"Successfully found links using selector: '{selector}'")
                break
        
        if not link_elements:
            print("No search result links found on this page. Assuming end of results.")
            consecutive_empty_pages += 1
            if consecutive_empty_pages >= 2:  # Stop after 2 consecutive empty pages
                print("Multiple consecutive empty pages. Stopping search.")
                break
            start_index += 10
            page_number += 1
            continue

        new_results_on_page = 0
        for rank_on_page, link in enumerate(link_elements, 1):
            url = link.get('href')
            if url and url.startswith("http"):
                if "/url?q=" in url:
                    url = parse_qs(urlparse(url).query).get('q', [url])[0]
                
                try:
                    domain = urlparse(url).netloc
                    if any(excluded in domain for excluded in EXCLUDED_DOMAINS):
                        continue
                except Exception:
                    continue
                
                if (not url.startswith("https://www.google.com/search?q=") and 
                    url not in urls_seen):
                    
                    results_found.append({
                        'url': url,
                        'page_number': page_number,
                        'rank_on_page': rank_on_page
                    })
                    urls_seen.add(url)
                    new_results_on_page += 1
        
        # Reset consecutive empty pages counter if we found new results
        if new_results_on_page > 0:
            consecutive_empty_pages = 0
        else:
            consecutive_empty_pages += 1
            print(f"No new results on page {page_number}. Consecutive empty pages: {consecutive_empty_pages}")
        
        # Stop if no new results found on multiple consecutive pages
        if consecutive_empty_pages >= 3:
            print("Too many consecutive pages with no new results. Stopping search.")
            break
        
        start_index += 10
        page_number += 1
        time.sleep(random.uniform(2, 4))

    print(f"Google search scrape finished. Found {len(results_found)} new unique results.")
    return results_found[:num_results]


def fetch_html_with_selenium(url, timeout=30):
    """
    Fetch HTML content using Selenium WebDriver for normal scraping.
    Returns HTML content or None if failed.
    """
    print(f"Fetching {url} via Selenium...")
    
    options = Options()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')
    options.add_argument(f'--user-agent={random.choice(USER_AGENTS)}')
    
    driver = None
    try:
        driver = webdriver.Chrome(options=options)
        driver.set_page_load_timeout(timeout)
        
        driver.get(url)
        
        # Wait for page to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Get page source
        html = driver.page_source
        print(f"Successfully fetched {url} via Selenium")
        return html
        
    except (TimeoutException, WebDriverException) as e:
        print(f"Selenium fetch failed for {url}: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error in Selenium fetch for {url}: {e}")
        return None
    finally:
        if driver:
            driver.quit()


def smart_fetch_html(url, max_retries=2):
    """
    Smart fetch function that tries Selenium first, then Scraper API for errors.
    This helps reduce Scraper API usage by only using it when necessary.
    
    Returns:
        tuple: (html_content, used_scraper_api)
    """
    print(f"Smart fetching {url}...")
    
    # First attempt: Try Selenium (free, no API credits)
    html = fetch_html_with_selenium(url)
    
    if html:
        # Check if the content indicates an error/blocked page
        if _is_error_page(html):
            print(f"Error page detected for {url}, trying Scraper API...")
            scraper_html = fetch_html(url)  # This uses Scraper API
            if scraper_html:
                print(f"Scraper API successful for {url}")
                return scraper_html, True
            else:
                print(f"Scraper API also failed for {url}")
                return html, False  # Return original Selenium result
        else:
            print(f"Selenium successful for {url}")
            return html, False
    
    # Selenium failed, try Scraper API
    print(f"Selenium failed for {url}, trying Scraper API...")
    scraper_html = fetch_html(url)
    if scraper_html:
        print(f"Scraper API successful for {url}")
        return scraper_html, True
    else:
        print(f"Both Selenium and Scraper API failed for {url}")
        return None, False


def _is_error_page(html):
    """
    Check if the HTML content indicates an error page or blocked access.
    Returns True if it's an error page, False otherwise.
    """
    if not html:
        return True
    
    # Convert to lowercase for case-insensitive matching
    html_lower = html.lower()
    
    # Common error indicators
    error_indicators = [
        'access denied',
        'forbidden',
        '403 forbidden',
        '404 not found',
        'page not found',
        'access blocked',
        'blocked by administrator',
        'cloudflare',
        'checking your browser',
        'please wait',
        'captcha',
        'robot verification',
        'security check',
        'rate limited',
        'too many requests',
        'service unavailable',
        'temporarily unavailable',
        'maintenance mode',
        'under maintenance',
        'server error',
        'internal server error',
        'bad gateway',
        'gateway timeout',
        'service unavailable'
    ]
    
    # Check for error indicators
    for indicator in error_indicators:
        if indicator in html_lower:
            print(f"Error indicator found: '{indicator}'")
            return True
    
    # Check for very short content (likely an error page)
    if len(html.strip()) < 500:
        print("Very short content detected, likely an error page")
        return True
    
    # Check for common error page patterns
    error_patterns = [
        r'<title>.*?(error|forbidden|not found|blocked|denied).*?</title>',
        r'<h1>.*?(error|forbidden|not found|blocked|denied).*?</h1>',
        r'status.*?[45]\d{2}',  # HTTP 4xx or 5xx status codes
    ]
    
    for pattern in error_patterns:
        if re.search(pattern, html_lower):
            print(f"Error pattern found: '{pattern}'")
            return True
    
    return False


