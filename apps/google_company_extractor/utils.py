import re
import time
import json
import os
from bs4 import BeautifulSoup
# --- CRITICAL FIX: Add quote_plus to the import line ---
from urllib.parse import urlparse, urljoin, unquote, quote_plus 
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.support.ui import WebDriverWait
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
import tldextract
import requests
import random
from django.conf import settings
from django.utils import timezone


# A list of common user agents to rotate for web requests.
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

# Regex for finding email addresses.
EMAIL_REGEX = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
# Regex for finding phone numbers (supports various formats).
PHONE_REGEX = re.compile(r'(\+?\d{1,3}[-\.\s]?)?(\(?\d{2,5}\)?[-\.\s]?)?(\d{3,5}[-\.\s]?\d{4,6})\b')
# Strict regexes for specific Indian company registration numbers (CIN, GSTIN).
STRICT_REGNO_REGEXES = [ re.compile(r'\b[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}\b', re.IGNORECASE), re.compile(r'\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b', re.IGNORECASE), ]
# Regex for finding registration numbers preceded by keywords.
KEYWORD_REGNO_REGEX = re.compile( r'\b(CIN|GSTIN|Reg\.IBLE\s?No\.IBLE|Corporate\sIdentity\sNumber)\s*[:\-]\s*([A-Z0-9\-]{15,22})\b', re.IGNORECASE )
# Strict regexes for matching official social media profile URLs.
STRICT_SOCIAL_LINK_REGEXES = { 'linkedin': re.compile(r'https?://(www\.)?linkedin\.com/company/[\w-]+/?$'), 'twitter': re.compile(r'https?://(www\.)?(twitter|x)\.com/[\w.-]+/?$'), 'facebook': re.compile(r'https?://(www\.)?facebook\.com/[\w.-]+/?$'), 'instagram': re.compile(r'https?://(www\.)?instagram\.com/(\w+)/?$'), 'youtube': re.compile(r'https?://(www\.)?youtube\.com/(user|channel|@|c)/[\w-]+/?$') }
# Keywords to filter out irrelevant social links (e.g., share buttons, login pages).
SOCIAL_NEGATIVE_KEYWORDS = ['/in/', '/sharer', '/intent/tweet', '/people/', '/groups/', '/posts/', '/status/', 'login', 'jobs']




# --- DEBUG LOGGER CLASS ---
class DebugLogger:
    """A helper class to manage writing debug files for a specific query run."""
    def __init__(self, query_pk):
        # Define the base directory for all logs.
        self.log_dir = os.path.join(settings.MEDIA_ROOT, 'debug_logs', 'company_extractor', f'query_{query_pk}')
        os.makedirs(self.log_dir, exist_ok=True)
        self.step_counter = 1
        # Clear old logs for this query if they exist
        with open(os.path.join(self.log_dir, 'summary_log.txt'), 'w') as f:
            f.write(f"--- New Debug Session Started at {timezone.now()} ---")

    def _get_step(self):
        """Returns a formatted step number to keep logs in order."""
        step = f"{self.step_counter:02d}"
        self.step_counter += 1
        return step

    def log_html(self, name, content):
        """Saves a snapshot of HTML content to a file."""
        if not content: return
        # Remove scheme for cleaner filenames, replace invalid chars
        safe_name = re.sub(r'[^a-zA-Z0-9_\-.]', '_', name.replace('https://', '').replace('http://', ''))
        filename = f"{self._get_step()}_{safe_name}.html"
        filepath = os.path.join(self.log_dir, filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"[DEBUG] Saved HTML log: {filename}")
        except Exception as e:
            print(f"[DEBUG] ERROR writing HTML log {filename}: {e}")

    def log_text(self, message):
        """Writes a message to the summary log file."""
        filepath = os.path.join(self.log_dir, 'summary_log.txt')
        with open(filepath, 'a', encoding='utf-8') as f:
            f.write(f"[{timezone.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
        print(f"[DEBUG] Logged: {message}")


# --- API REQUESTS ---

def make_scraperapi_request(url, is_google=False, premium=False):
    """
    Makes a request through ScraperAPI.
    --- NOTE: Assumes 'url' is a properly formed http/https URL. ---
    """
    api_key = getattr(settings, 'SCRAPER_API_KEY', None)
    if not api_key:
        print("[FATAL] SCRAPER_API_KEY is not configured in settings.")
        return None

    params = {
        'api_key': api_key,
        'url': url,
    }

    # For Google, we almost always need JS rendering and premium proxies.
    if is_google or premium:
        params['render'] = 'true'
        params['premium'] = 'true'

    try:
        # Set a reasonable timeout
        response = requests.get('http://api.scraperapi.com', params=params, timeout=120)
        
        # Raise an exception for 4xx or 5xx status codes
        response.raise_for_status()
        
        # ScraperAPI can return a 200 status but with an error message in the body
        if "Request failed" in response.text or "Your account has been blocked" in response.text:
            print(f"[ERROR] ScraperAPI returned an error message for {url}: {response.text[:200]}")
            return None
            
        return response
        
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] ScraperAPI request failed for {url}. Error: {e}")
        return None


def _parse_ai_overview_html(html, query):
    """
    A helper function to parse HTML and extract structured data or disambiguation options.
    It handles both the specific JSON format and generic organic links.
    """
    if not html:
        return {'status': 'not_found', 'data': {'error': 'HTML content was empty.'}, 'urls': []}

    soup = BeautifulSoup(html, 'html.parser')
    
    # --- PRIORITY 1: Look for the JSON data block inside a <code> tag ---
    json_block = soup.find('code')
    if json_block and json_block.string:
        try:
            data = json.loads(json_block.string)
            
            # Use the most descriptive list found for disambiguation/data
            main_list_key = 'eta_solutions_companies' if data.get('eta_solutions_companies') else \
                            'companies' if data.get('companies') else \
                            'similar_sounding_companies'
            
            all_companies = data.get(main_list_key, [])
            
            if all_companies:
                options = []
                for company in all_companies:
                    if company.get('name'):
                        # Dynamically find the most relevant description field
                        desc_field = company.get('relevance_to_saatvik_solar') or company.get('industry') or company.get('description', '')
                        options.append({'text': f"{company['name']} ({desc_field[:50]}...)", 'query': company['name']})
                
                if options:
                    print(f"[INFO] Disambiguation JSON found. Presenting {len(options)} options.")
                    # We return this as a disambiguation/multi-choice status
                    return {'status': 'disambiguation', 'options': options, 'data': {}}
        except (json.JSONDecodeError, AttributeError, TypeError) as e:
            print(f"[WARNING] Failed to parse JSON block: {e}")

    # --- PRIORITY 2: Fallback to scraping organic search result URLs ---
    urls = []
    # This logic is correct for organic links from a standard search page
    for result_container in soup.select("div.MjjYud"):
        link_tag = result_container.select_one("a") 
        if link_tag and 'href' in link_tag.attrs:
            href = link_tag['href']
            if href.startswith('/url?q='):
                clean_url = unquote(href.split('/url?q=')[1].split('&sa=')[0])
                if clean_url.startswith('http'):
                    urls.append(clean_url)
            elif href.startswith('http'):
                urls.append(href)
    
    unique_urls = list(dict.fromkeys(urls))
    
    # Return urls found if we couldn't find structured data
    status = 'success_fallback' if unique_urls else 'not_found'
    return {'status': status, 'data': {}, 'urls': unique_urls}


def get_google_search_data(query, logger=None):
    """
    Master function to get the data from Google Search using the best available method.
    It executes the full search sequence and returns the parsed result.
    """
    # Use the aggressive query that we know works for structured data
    targeted_query_text = f"{query} similar name companies in json"
    
    html = None
    
    # --- Tier 1: Premium Rendered API Request ---
    if logger: logger.log_text("Tier 1: Attempting PREMIUM RENDERED ScraperAPI request.")
    try:
        # CRITICAL FIX 1: Construct the full URL for the targeted query
        encoded_query = quote_plus(targeted_query_text)
        targeted_search_url = f"https://www.google.com/search?q={encoded_query}&hl=en"
        
        response = make_scraperapi_request(targeted_search_url, is_google=True, premium=True)
        html = response.text if response else None
        
        if html:
            logger.log_html("01_premium_api_result", html)
            parsed_result = _parse_ai_overview_html(html, query)
            if parsed_result.get('status') != 'not_found':
                 return parsed_result
        
        logger.log_text("Tier 1 FAILED to find structured data. Proceeding to fallback search.")

    except Exception as e:
        logger.log_text(f"Tier 1 FAILED with unhandled exception: {e}")

    # --- Tier 2: Local Selenium Fallback (Last Resort) ---
    if logger: logger.log_text("Tier 2: Falling back to LOCAL SELENIUM for organic URLs.")
    driver = None
    try:
        options = webdriver.ChromeOptions()
        options.add_argument('--headless'); options.add_argument('--no-sandbox'); options.add_argument('--disable-dev-shm-usage')
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
        
        # Search for the original, clean query to get organic links
        clean_search_url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en"
        driver.get(clean_search_url)
        WebDriverWait(driver, 25).until(EC.presence_of_element_located((By.ID, "search")))
        html = driver.page_source
        logger.log_html("02_local_selenium_fallback_result", html)

        parsed_result = _parse_ai_overview_html(html, query) 
        parsed_result['status'] = 'success_fallback' if parsed_result.get('urls') else 'not_found'
        return parsed_result

    except Exception as e:
        logger.log_text(f"Tier 2 FAILED with exception: {e}")
        return {'status': 'not_found', 'data': {'error': f'Local Selenium failed: {e}'}, 'urls': []}
    finally:
        if driver:
            driver.quit()


def search_company_urls(query, max_results=50):
    """
    Performs a Google search using ScraperAPI (Premium) and returns a list of result URLs.
    --- CRITICAL FIX: Properly constructs the Google search URL before calling the API. ---
    """
    print(f"[INFO] Searching for '{query}' using ScraperAPI (Premium)...")
    
    # CRITICAL FIX 1: Construct the full URL and URL-encode the query
    encoded_query = quote_plus(query)
    search_url = f"https://www.google.com/search?q={encoded_query}&num={min(max_results, 100)}&hl=en"
    
    # Use premium for high reliability on Google search
    response = make_scraperapi_request(search_url, is_google=True, premium=True)
    
    if not response:
        print("[FATAL] Google search via ScraperAPI failed.")
        return []
    
    # ... (the rest of the function remains the same and uses the returned HTML) ...
    soup = BeautifulSoup(response.text, 'html.parser')
    urls = []
    
    # Iterate through Google search result containers.
    for result_container in soup.select("div.MjjYud"):
        link_tag = result_container.select_one("a") 
        if link_tag and 'href' in link_tag.attrs:
            href = link_tag['href']
            # Clean up Google's redirect URLs.
            if href.startswith('/url?q='):
                clean_url = unquote(href.split('/url?q=')[1].split('&sa=')[0])
                if clean_url.startswith('http'):
                    urls.append(clean_url)
            elif href.startswith('http'):
                urls.append(href)
    
    unique_urls = list(dict.fromkeys(urls))
    print(f"[INFO] Found {len(unique_urls)} unique URLs for query '{query}'.")
    return unique_urls



def perform_intelligent_google_search(query, logger=None):
    """
    Attempts to fetch Google Search results using a robust fallback strategy.
    Tier 1: Premium ScraperAPI Request.
    Tier 2: Local Selenium as a last resort.
    """
    search_url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en"
    html = None
    method_used = "none"

    # --- Tier 1: Premium JavaScript-enabled ScraperAPI Request ---
    if logger: logger.log_text("Tier 1: Attempting PREMIUM RENDERED ScraperAPI request.")
    try:
        # We go straight to the premium request as it's required for protected domains like Google
        response = make_scraperapi_request(search_url, is_google=True, premium=True)
        html = response.text if response else None
        
        if html:
            if logger: logger.log_html("tier_1_premium_api_result", html)
            # Check for a valid results page, not a block page
            if '<div class="MjjYud">' in html or '<code>' in html:
                if logger: logger.log_text("Tier 1 SUCCESS: Found valid content.")
                method_used = "premium_api"
                return html, method_used
            else:
                if logger: logger.log_text("Tier 1 FAILED: Page was returned but contained no results (likely a soft block).")
                html = None # Reset to trigger fallback
        else:
             if logger: logger.log_text("Tier 1 FAILED: API call returned no HTML.")

    except Exception as e:
        if logger: logger.log_text(f"Tier 1 FAILED with exception: {e}")

    # --- Tier 2: Full Local Selenium Fallback (Last Resort) ---
    if not html:
        if logger: logger.log_text("Tier 2: Premium API failed. Falling back to LOCAL SELENIUM.")
        driver = None
        try:
            options = webdriver.ChromeOptions()
            options.add_argument('--headless'); options.add_argument('--no-sandbox'); options.add_argument('--disable-dev-shm-usage')
            driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
            
            driver.get(search_url)
            # Wait for the main results container to be present
            WebDriverWait(driver, 25).until(EC.presence_of_element_located((By.ID, "search")))
            html = driver.page_source
            if logger: logger.log_html("tier_2_local_selenium_result", html)
            
            if html:
                 if logger: logger.log_text("Tier 2 SUCCESS: Fetched HTML with local Selenium.")
                 method_used = "local_selenium"
            else:
                 if logger: logger.log_text("Tier 2 FAILED: Local Selenium also failed to get HTML.")
        except Exception as e:
             if logger: logger.log_text(f"Tier 2 FAILED with exception: {e}")
        finally:
            if driver:
                driver.quit()

    return html, method_used


def extract_details_from_ai_overview(company_name):
    """
    Attempts to extract key company details (founder, year, revenue) by parsing
    Google's AI Overview (SGE) results. This is a "fast path" to avoid deep scraping.
    """
    print(f"[INFO] Attempting AI Overview extraction for '{company_name}'...")
    # Construct a query likely to trigger a detailed AI summary.
    query = f"founder, founded year, and revenue for {company_name}"
    search_url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en"
    
    response = make_scraperapi_request(search_url, is_google=True)
    if not response:
        print("[WARNING] AI Overview request failed.")
        return None

    soup = BeautifulSoup(response.text, 'html.parser')
    
    # NOTE: These selectors target Google's AI-generated content and are subject to change.
    # We look for common containers for this type of content.
    ai_overview_container = soup.select_one('div.i8aT3c, div[data-sgrd], div.LGOjhe')
    
    if not ai_overview_container:
        print("[INFO] No AI Overview container found in the search results.")
        return None
        
    overview_text = ai_overview_container.get_text(separator='\n')
    details = {}
    
    # Define regex patterns to find key details within the AI summary text.
    patterns = {
        'founder_name': re.compile(r'Founder(?:s)?\s*:\s*([^\n]+)', re.IGNORECASE),
        'founded_year': re.compile(r'Founded\s*:\s*.*?(\d{4})', re.IGNORECASE),
        'revenue': re.compile(r'Revenue\s*:\s*([^\n]+)', re.IGNORECASE)
    }
    
    for key, pattern in patterns.items():
        match = pattern.search(overview_text)
        if match:
            # Clean up the extracted value.
            value = match.group(1).strip().replace('(s)', '')
            details[key] = value
            print(f"[SUCCESS] AI Overview found '{key}': {value}")
            
    return details if details else None



def analyze_and_save_site_data(driver, cq, url, company_name, is_official=False, logger=None):
    """
    Helper function to analyze a single site and save its data to the DB, with logging.
    """
    if logger: logger.log_text(f"Fetching HTML for site: {url}")
    site_html = fetch_html_enhanced(driver, url)
    if logger: logger.log_html(f"site_{url.replace('://', '_').replace('/', '_')}", site_html)
    
    if logger: logger.log_text(f"Analyzing content from: {url}")
    data = analyze_site(driver, url, company_name)
    if logger: logger.log_text(f"Extracted data: {json.dumps(data, indent=2) if data else 'None'}")

    if not data: return

    site, _ = ExtractedSite.objects.get_or_create(company_query=cq, url=url)
    site.is_official = is_official
    site.title = data.get('title') or ''
    site.save()

    has_contact_info = any([data.get('emails'), data.get('phones'), data.get('social_links'), data.get('addresses') != ['No address available'], data.get('registration_numbers')])
    if has_contact_info:
        ContactInfo.objects.update_or_create(
            site=site,
            defaults={
                'emails': ",".join(data.get('emails', [])), 'phones': ",".join(data.get('phones', [])),
                'addresses': " || ".join(data.get('addresses', [])), 'social_links': json.dumps(data.get('social_links', {})),
                'registration_numbers': ",".join(data.get('registration_numbers', []))
            }
        )


def scrape_ai_overview_sequentially(query, logger=None):
    """
    Orchestrates a sequence of targeted queries to extract all possible data
    from Google's AI Overview using ScraperAPI.
    """
    final_data = {}
    
    # --- Query 1: Check for Disambiguation and Similar Companies ---
    logger.log_text("Phase 1: Querying for similar companies (disambiguation check).")
    q1 = f"{query} similar name companies in json"
    response1 = make_scraperapi_request(f"https://www.google.com/search?q={quote_plus(q1)}&hl=en", is_google=True)
    html1 = response1.text if response1 else None
    logger.log_html("01_disambiguation_check_page", html1)
    
    result1 = _parse_ai_overview_html(html1)
    logger.log_text(f"Phase 1 Result: {json.dumps(result1, indent=2)}")

    # If disambiguation is found, stop immediately and return for user input.
    if result1.get('status') == 'disambiguation':
        return result1, final_data

    # --- Query 2: Get Core Details (Founder, Year, Revenue) ---
    logger.log_text("Phase 2: Querying for core company details.")
    q2 = f"founder, founded year, and revenue for {query}"
    response2 = make_scraperapi_request(f"https://www.google.com/search?q={quote_plus(q2)}&hl=en", is_google=True)
    html2 = response2.text if response2 else None
    logger.log_html("02_core_details_page", html2)

    result2 = _parse_ai_overview_html(html2)
    logger.log_text(f"Phase 2 Result: {json.dumps(result2, indent=2)}")
    if result2.get('status') == 'success':
        final_data.update(result2.get('data', {}))

    # --- Query 3: Get Contact Details (Website, Phone) ---
    logger.log_text("Phase 3: Querying for contact details.")
    q3 = f"official website and phone number for {query}"
    response3 = make_scraperapi_request(f"https://www.google.com/search?q={quote_plus(q3)}&hl=en", is_google=True)
    html3 = response3.text if response3 else None
    logger.log_html("03_contact_details_page", html3)

    result3 = _parse_ai_overview_html(html3)
    logger.log_text(f"Phase 3 Result: {json.dumps(result3, indent=2)}")
    if result3.get('status') == 'success':
        final_data.update(result3.get('data', {}))

    # After all queries, determine the final status
    if final_data:
        return {'status': 'success'}, final_data
    else:
        return {'status': 'not_found'}, {}

def scrape_ai_overview_with_selenium(driver, query):
    """
    Uses Selenium to perform a Google search and intelligently scrapes the AI Overview. 
    
    This function is built to be robust:
    1.  It will not crash if Google's HTML layout changes.
    2.  It safely checks for the existence of elements before trying to extract data.
    3.  It returns both the processed result and the raw HTML for logging purposes.

    Args:
        driver: An active Selenium WebDriver instance.
        query (str): The company name or search query.

    Returns:
        tuple: A tuple containing:
            - result (dict): A dictionary with 'status' and 'data'/'options'.
            - html (str): The raw HTML content of the search results page.
    """
    print(f"[INFO] Performing Selenium-based AI Overview search for: '{query}'")
    search_url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en"
    
    html = fetch_html_enhanced(driver, search_url)
    
    # If fetching the page fails entirely, return immediately.
    if not html:
        result = {'status': 'not_found', 'data': {'error': 'Failed to fetch search page HTML.'}}
        return result, None

    soup = BeautifulSoup(html, 'html.parser')
    
    # --- Step 1: Check for Disambiguation (Safely) ---
    disambiguation_heading = soup.find('div', class_='PyJv1b')
    if disambiguation_heading and 'including results for' in disambiguation_heading.get_text(strip=True).lower():
        options = []
        option_links = soup.select('a.k8XOCe')
        if option_links:
            for link in option_links:
                text = link.get_text(strip=True)
                href = link.get('href')
                # Safeguard: Ensure both text and href were actually found.
                if text and href:
                    options.append({'text': text, 'query': href})
            
            if options:
                print(f"[INFO] Disambiguation detected. Presenting options to user.")
                result = {'status': 'disambiguation', 'options': options}
                return result, html

    # --- Step 2: Find the main AI Overview Container ---
    # These selectors are ordered by likelihood. If one fails, it tries the next.
    ai_container = soup.select_one('div.i8aT3c, div[data-sgrd], div.LGOjhe')
    if not ai_container:
        print("[INFO] No AI Overview container found.")
        result = {'status': 'not_found', 'data': {}}
        return result, html

    # --- Step 3: Extract Key-Value Data Sequentially (Safely) ---
    extracted_data = {}
    # Find all potential data rows within the AI container.
    data_rows = ai_container.select('div.PZPZlf, div.d53xlf')
    for row in data_rows:
        key_tag = row.select_one('div.yzVI1d, div.z3soLe')
        value_tag = row.select_one('div.kno-rdesc, div.Z0LcW')
        
        # This is the critical safeguard: only proceed if both tags were found.
        if key_tag and value_tag:
            key = key_tag.get_text(strip=True).lower().replace(':', '')
            value = value_tag.get_text(strip=True)
            
            if 'founder' in key: extracted_data['founder_name'] = value
            elif 'founded' in key:
                # Safely extract the year using regex
                year_match = re.search(r'\d{4}', value)
                if year_match:
                    extracted_data['founded_year'] = year_match.group(0)
                else:
                    extracted_data['founded_year'] = value
            elif 'revenue' in key: extracted_data['revenue'] = value

    # --- Step 4: Extract the Official Website (Safely) ---
    official_site_link = ai_container.select_one('a.ab_button[href*="url"]')
    # Safeguard: Check if the link and its href attribute exist.
    if official_site_link and official_site_link.get('href'):
        try:
            href = official_site_link.get('href')
            # Safely parse the URL from Google's redirect.
            clean_url = unquote(href.split('/url?q=')[1].split('&sa=')[0])
            extracted_data['official_site'] = clean_url
        except IndexError:
            # This happens if the href format is unexpected.
            print("[WARNING] Could not parse official site URL from href attribute.")

    if not extracted_data:
        print("[INFO] AI container was found, but no structured data could be extracted.")
        result = {'status': 'not_found', 'data': {}}
        return result, html

    print(f"[SUCCESS] AI Overview successfully scraped. Data: {extracted_data}")
    result = {'status': 'success', 'data': extracted_data}
    return result, html



def normalize_url(url):
    """Ensures a URL starts with a scheme (http://)."""
    if not url or not isinstance(url, str): return None
    if not url.startswith("http"): return "http://" + url
    return url

def fetch_html_enhanced(driver, url):
    """
    Uses Selenium to fetch the full HTML of a page after JavaScript has loaded.
    Includes scrolling to trigger lazy-loaded content.
    """
    url = normalize_url(url)
    if not url: return None
    try:
        driver.get(url)
        # Wait for the page to be fully loaded.
        WebDriverWait(driver, 15).until(lambda d: d.execute_script('return document.readyState') == 'complete')
        # Scroll down to load dynamic content.
        for _ in range(2):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);"); time.sleep(0.5)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);"); time.sleep(1)
        return driver.page_source
    except Exception as e:
        print(f"[ERROR] Selenium could not fetch {url}: {e}")
        return None

def extract_emails(text):
    """Extracts unique email addresses from a block of text."""
    # The filter prevents matching emails ending in image extensions.
    return list(set([email for email in EMAIL_REGEX.findall(text) if not email.lower().endswith(('.png', '.jpg', '.jpeg', '.gif'))]))

def extract_phones(text):
    """Extracts and cleans unique phone numbers from a block of text."""
    cleaned_phones = set()
    for match in PHONE_REGEX.finditer(text):
        phone_string = match.group(0)
        # Normalize by removing non-digit characters (except '+').
        cleaned_num = re.sub(r'[^\d\+]', '', phone_string)
        # Basic validation on length to reduce false positives.
        if 8 <= len(re.sub(r'[^0-9]', '', cleaned_num)) <= 15:
            cleaned_phones.add(phone_string.strip())
    return list(cleaned_phones)

def extract_social_links(soup, company_name):
    """
    Extracts social media links and validates them against the company name
    to ensure they are official profiles, not random links on the page.
    """
    links = {platform: set() for platform in STRICT_SOCIAL_LINK_REGEXES.keys()}
    
    # Create a simplified version of the company name for matching.
    # e.g., "CEAT Tyres Limited" -> "ceat"
    name_keywords = re.split(r'[\s-]', company_name.lower())
    primary_keyword = name_keywords[0] if name_keywords else ""

    for a in soup.find_all('a', href=True):
        href = a.get('href', '').strip('/')
        
        # Basic filtering to ignore irrelevant links like 'share' or 'login'.
        if any(keyword in href for keyword in SOCIAL_NEGATIVE_KEYWORDS):
            continue
            
        for platform, regex in STRICT_SOCIAL_LINK_REGEXES.items():
            if regex.match(href):
                # Validation Step: Check if the company name is in the link URL.
                parsed_url = urlparse(href)
                # Clean the path (e.g., /company/ceat-tyres -> ceattyres).
                path_cleaned = parsed_url.path.lower().replace('/company/', '').replace('/', '').replace('-', '').replace('_', '')
                
                # If the primary keyword of the company name is in the URL path, it's likely a match.
                if primary_keyword and primary_keyword in path_cleaned:
                    links[platform].add(href)
                    
    return {platform: list(link_set) for platform, link_set in links.items() if link_set}


def extract_addresses(soup):
    """Extracts potential physical addresses from the page content."""
    addresses = set()
    # Look for specific HTML5 address tags.
    for tag in soup.find_all(['address', lambda t: t.has_attr('itemprop') and 'address' in t['itemprop']]):
        addresses.add(re.sub(r'\s+', ' ', tag.get_text(separator=', ', strip=True)))
    # A heuristic: find a 6-digit pincode and grab the surrounding lines.
    body_text = soup.get_text('\n', strip=True)
    lines = body_text.split('\n')
    pincode_regex = re.compile(r'\b\d{6}\b')
    for i, line in enumerate(lines):
        if pincode_regex.search(line):
            context_lines = [l.strip() for l in lines[max(0, i-4):i+3] if l.strip() and len(l) > 2 and len(l) < 300]
            if len(context_lines) > 2:
                addresses.add(re.sub(r'\s+', ' ', ", ".join(context_lines)))
    return list(addresses) if addresses else ['No address available']

def extract_registration_numbers(text):
    """Extracts registration numbers using both strict patterns and keyword-based searches."""
    found = set()
    # Find matches for strict CIN/GSTIN patterns.
    for rx in STRICT_REGNO_REGEXES:
        for m in rx.findall(text): found.add(m.upper())
    # Find matches for patterns like "CIN: [number]".
    for match in KEYWORD_REGNO_REGEX.finditer(text):
        found.add(match.group(2).upper().strip())
    return list(found)

def analyze_site(driver, url, company_name):
    """
    Orchestrates the analysis of a single website URL.
    Fetches HTML, parses it, and extracts all relevant contact information.
    """
    html = fetch_html_enhanced(driver, url)
    if not html: return None
    soup = BeautifulSoup(html, 'html.parser')
    text = soup.get_text()
    title_tag = soup.title.string.strip() if soup.title and soup.title.string else ''
    return {
        'url': url, 'title': title_tag, 'emails': extract_emails(text), 'phones': extract_phones(text),
        'social_links': extract_social_links(soup, company_name), 'addresses': extract_addresses(soup),
        'registration_numbers': extract_registration_numbers(text)
    }

def discover_internal_links(driver, base_url):
    """
    Finds relevant internal links on a website (e.g., 'contact', 'about us')
    to scan for additional information.
    """
    html = fetch_html_enhanced(driver, base_url)
    if not html: return set()
    soup = BeautifulSoup(html, 'html.parser')
    discovered_urls = set()
    try:
        base_domain = tldextract.extract(base_url).registered_domain
    except Exception: return set()
    # Keywords for identifying important pages.
    keywords = ['contact', 'about', 'legal', 'press', 'imprint', 'locations', 'support', 'media', 'investor', 'career', 'team', 'privacy', 'terms', 'service']
    for a in soup.find_all('a', href=True):
        href = a.get('href', '')
        full_url = urljoin(base_url, href)
        try:
            # Ensure the link is on the same domain.
            if tldextract.extract(full_url).registered_domain != base_domain: continue
        except Exception: continue
        # Check if keywords are in the URL or the link text.
        if any(keyword in full_url.lower() for keyword in keywords) or any(keyword in a.get_text(strip=True).lower() for keyword in keywords):
            # Exclude links to files.
            if not re.search(r'\.(pdf|jpg|png|svg|zip|mailto)$', full_url.lower()): discovered_urls.add(full_url)
    return discovered_urls

def find_official_website(urls, company_name):
    """
    Scores and identifies the most likely official website from a list of URLs.
    """
    if not urls or not company_name:
        return None

    # Prepare keywords from the company name.
    name_keywords = set(re.sub(r'[,.\s]+', ' ', company_name.lower()).split())
    irrelevant_words = {'pvt', 'ltd', 'limited', 'inc', 'corp', 'and', 'services', 'solutions'}
    name_keywords = name_keywords - irrelevant_words

    # Domains that are typically not the official company site.
    banned_domains = [
        'linkedin.com', 'twitter.com', 'facebook.com', 'youtube.com', 'instagram.com', 
        'zaubacorp.com', 'glassdoor.com', 'ambitionbox.com', 'moneycontrol.com', 
        'economictimes.indiatimes.com', 'wikipedia.org', 'indiamart.com', 'justdial.com',
        'owler.com', 'bloomberg.com'
    ]
    
    scored_urls = []

    for url in urls:
        try:
            ext = tldextract.extract(url)
            domain = ext.domain
            subdomain = ext.subdomain
            
            if ext.registered_domain in banned_domains:
                continue

            score = 0
            # Higher score if company name keywords are in the main domain.
            for keyword in name_keywords:
                if keyword in domain:
                    score += 50
            # Lower score for keywords in the subdomain.
            for keyword in name_keywords:
                if keyword in subdomain:
                    score += 10
            # Penalize long, deep URLs.
            if len(url.split('/')) > 4:
                score -= 10
            # Reward common top-level domains.
            if ext.suffix in ['com', 'org', 'in', 'co.in', 'net']:
                score += 5
            
            if score > 0:
                scored_urls.append({'url': url, 'score': score})
                print(f"[SCORING] URL: {url} | Score: {score}")

        except Exception:
            continue
            
    if not scored_urls:
        print("[WARNING] No suitable official website found after scoring.")
        # Fallback: return the first non-banned URL.
        for url in urls:
            if tldextract.extract(url).registered_domain not in banned_domains:
                print(f"[INFO] Fallback: Returning first available URL: {url}")
                return url
        return None
        
    best_match = sorted(scored_urls, key=lambda x: x['score'], reverse=True)[0]
    
    print(f"[SUCCESS] Best match found: {best_match['url']} with score {best_match['score']}")
    return best_match['url']

def extract_details_from_reliable_sources(driver, urls):
    """
    Extracts key company details (founder, revenue, etc.) by targeting
    high-trust sources like Wikipedia and ZaubaCorp.
    """
    details = {
        'founder_name': None,
        'founded_year': None,
        'revenue': None,
        'discovered_name': None,
        'registration_numbers': set()
    }
    
    def parse_wikipedia(soup):
        """
        A more robust parser specifically for Wikipedia infoboxes.
        It cleans citations, handles lists, and extracts data more reliably.
        """
        data = {}
        infobox = soup.select_one('table.infobox.vcard')
        if not infobox:
            return data

        def clean_cell_text(cell):
            """Helper to clean text from a table cell, removing citations."""
            if not cell: return None
            for sup in cell.find_all('sup', class_='reference'): sup.decompose()
            if cell.find('li'): return ', '.join([li.get_text(strip=True) for li in cell.find_all('li')])
            for br in cell.find_all('br'): br.replace_with(', ')
            return re.sub(r'\s+', ' ', cell.get_text(strip=True))

        # Map of Wikipedia labels to our database fields.
        field_map = {
            'Founder': 'founder_name',
            'Founders':'founder_name',
            'Founder(s)': 'founder_name',
            'Founded by': 'founder_name',
            'Founded': 'founded_year',
            'Revenue': 'revenue',
            'Legal name': 'discovered_name',
            'Traded as': 'discovered_name'
        }

        for label_text, key in field_map.items():
            label_tag = infobox.find('th', string=re.compile(r"\' + 'b' + re.escape(label_text) + r'\' + 'b', re.I"))
            if label_tag:
                value_cell = label_tag.find_next_sibling('td')
                if value_cell:
                    cleaned_value = clean_cell_text(value_cell)
                    if cleaned_value:
                        # Don't overwrite founder name if already found from a different label.
                        if key == 'founder_name' and data.get('founder_name'): continue
                        data[key] = cleaned_value
        
        # Use the page title as a fallback for the company's name.
        if not data.get('discovered_name') and soup.select_one('h1.firstHeading'):
            data['discovered_name'] = soup.select_one('h1.firstHeading').get_text(strip=True)
            
        return data

    # Define parsers for trusted data sources.
    source_parsers = {
        'zaubacorp.com': {
            'trust': 9,
            'parser': lambda soup: {
                'founded_year': soup.find('th', string='Date of Incorporation').find_next_sibling('td').text.split()[-1] if soup.find('th', string='Date of Incorporation') else None,
                'registration_numbers': {soup.find('th', string='CIN').find_next_sibling('td').text.strip()} if soup.find('th', string='CIN') else set(),
                'discovered_name': soup.select_one('h1').get_text(strip=True) if soup.select_one('h1') else None,
            }
        },
        'tracxn.com': {
            'trust': 7,
            'parser': lambda soup: {
                'founded_year': soup.find('div', string='Founded in').find_next_sibling('div').text.strip() if soup.find('div', string='Founded in') else None,
                'founder_name': soup.find('div', string='Founders').find_next_sibling('div').get_text(strip=True) if soup.find('div', string='Founders') else None,
            }
        },
        'wikipedia.org': {
            'trust': 8,
            'parser': parse_wikipedia
        }
    }

    # Sort URLs to prioritize the most trusted sources first.
    sorted_urls = sorted(urls, key=lambda u: source_parsers.get(tldextract.extract(u).registered_domain, {}).get('trust', 0), reverse=True)

    for url in sorted_urls:
        try:
            domain = tldextract.extract(url).registered_domain
        except Exception: continue

        if domain in source_parsers:
            print(f"[INFO] Analyzing reliable source: {url}")
            html = fetch_html_enhanced(driver, url)
            if not html: continue
            
            soup = BeautifulSoup(html, 'html.parser')
            try:
                extracted = source_parsers[domain]['parser'](soup)
                # Fill in details only if they haven't been found from a more trusted source yet.
                for key, value in extracted.items():
                    if value and not details.get(key): 
                        if isinstance(value, set):
                             details[key].update(v for v in value if v)
                        else:
                            details[key] = value.strip()
                        print(f"[SUCCESS] Found '{key}': {value} from {domain}")
            except Exception as e:
                print(f"[WARNING] Parser for {domain} failed: {e}")
                continue
    
    details['registration_numbers'] = list(details['registration_numbers'])
    return details



# --- NEW CLASS: Manages writing debug files ---
class DebugLogger:
    """A helper class to manage writing debug files for a specific query run."""
    def __init__(self, query_pk):
        # Define the base directory for all logs.
        # Ensure you have MEDIA_ROOT configured in your settings.py
        self.log_dir = os.path.join(settings.MEDIA_ROOT, 'debug_logs', 'company_extractor', f'query_{query_pk}')
        os.makedirs(self.log_dir, exist_ok=True)
        self.step_counter = 1
        # Clear old logs for this query if they exist
        with open(os.path.join(self.log_dir, 'summary_log.txt'), 'w') as f:
            f.write(f"--- New Debug Session Started at {timezone.now()} ---\n")

    def _get_step(self):
        """Returns a formatted step number to keep logs in order."""
        step = f"{self.step_counter:02d}"
        self.step_counter += 1
        return step

    def log_html(self, name, content):
        """Saves a snapshot of HTML content to a file."""
        if not content: return
        safe_name = re.sub(r'[^a-zA-Z0-9_\-.]', '_', name)
        filename = f"{self._get_step()}_{safe_name}.html"
        filepath = os.path.join(self.log_dir, filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"[DEBUG] Saved HTML log: {filename}")
        except Exception as e:
            print(f"[DEBUG] ERROR writing HTML log {filename}: {e}")

    def log_text(self, message):
        """Writes a message to the summary log file."""
        filepath = os.path.join(self.log_dir, 'summary_log.txt')
        with open(filepath, 'a', encoding='utf-8') as f:
            f.write(f"[{timezone.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
        print(f"[DEBUG] Logged: {message}")
