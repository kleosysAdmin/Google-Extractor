
import re
import time
from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urlparse, urljoin
from selenium.common.exceptions import WebDriverException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
import tldextract


EMAIL_REGEX = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
PHONE_REGEX = re.compile(r'(\+?\d{1,3}[-\.\s]?)?(\(?\d{2,5}\)?[-\.\s]?)?(\d{3,5}[-\.\s]?\d{4,6})\b')

STRICT_REGNO_REGEXES = [
    # CIN (Corporate Identification Number)
    re.compile(r'\b[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}\b', re.IGNORECASE),
    # GSTIN (Goods and Services Tax Identification Number)
    re.compile(r'\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b', re.IGNORECASE),
]
KEYWORD_REGNO_REGEX = re.compile(
    r'\b(CIN|GSTIN|Reg\.?\s?No\.?|Corporate\sIdentity\sNumber)\s*[:\-]\s*([A-Z0-9\-]{15,22})\b', 
    re.IGNORECASE
)

STRICT_SOCIAL_LINK_REGEXES = {
    'linkedin': re.compile(r'https?://(www\.)?linkedin\.com/company/[\w-]+/?$'),
    'twitter': re.compile(r'https?://(www\.)?(twitter|x)\.com/[\w.-]+/?$'),
    'facebook': re.compile(r'https?://(www\.)?facebook\.com/[\w.-]+/?$'),
    'instagram': re.compile(r'https?://(www\.)?instagram\.com/[\w.-]+/?$'),
    'youtube': re.compile(r'https?://(www\.)?youtube\.com/(user|channel|@|c)/[\w-]+/?$')
}
SOCIAL_NEGATIVE_KEYWORDS = ['/in/', '/sharer', '/intent/tweet', '/people/', '/groups/', '/posts/', '/status/', 'login', 'jobs']


def normalize_url(url):
    if not url or not isinstance(url, str): return None
    if not url.startswith("http"): return "http://" + url
    return url

def fetch_html_enhanced(driver, url):
    url = normalize_url(url)
    if not url: return None
    try:
        driver.get(url)
        WebDriverWait(driver, 10).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )
        for _ in range(2):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
            time.sleep(0.5)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
        return driver.page_source
    except TimeoutException:
        print(f"[WARNING] Timed out waiting for page to load on {url}. Returning HTML as is.")
        return driver.page_source
    except WebDriverException as e:
        print(f"[ERROR] Selenium could not fetch {url}: {e}")
        return None


def extract_emails(text):
    emails = EMAIL_REGEX.findall(text)
    return list(set([email for email in emails if not email.lower().endswith(('.png', '.jpg', '.jpeg', '.gif'))]))

def extract_phones(text):
    raw_matches = PHONE_REGEX.finditer(text)
    cleaned_phones = set()
    for match in raw_matches:
        phone_string = match.group(0)
        # Clean the number but preserve '+' for country codes
        cleaned_num = re.sub(r'[^\d\+]', '', phone_string)
        if 8 <= len(re.sub(r'[^0-9]', '', cleaned_num)) <= 15: # Count only digits for length check
            cleaned_phones.add(phone_string.strip())
    return list(cleaned_phones)

def extract_social_links(soup, company_name):
    links = {platform: set() for platform in STRICT_SOCIAL_LINK_REGEXES.keys()}
    for a in soup.find_all('a', href=True):
        href = a.get('href', '').strip('/')
        if any(keyword in href for keyword in SOCIAL_NEGATIVE_KEYWORDS):
            continue
        for platform, regex in STRICT_SOCIAL_LINK_REGEXES.items():
            if regex.match(href):
                links[platform].add(href)
    for a in soup.find_all('a', href=True):
        href = a.get('href', '')
        if any(keyword in href for keyword in SOCIAL_NEGATIVE_KEYWORDS):
            continue
        for platform in links.keys():
            if f'{platform}.com' in href:
                path = urlparse(href).path
                if path and len(path.split('/')) < 4:
                    links[platform].add(href)
    return {platform: list(link_set) for platform, link_set in links.items() if link_set}

def extract_addresses(soup):
    addresses = set()
    for tag in soup.find_all(['address', lambda t: t.has_attr('itemprop') and 'address' in t['itemprop']]):
        addresses.add(re.sub(r'\s+', ' ', tag.get_text(separator=', ', strip=True)))
    body_text = soup.get_text('\n', strip=True)
    lines = body_text.split('\n')
    pincode_regex = re.compile(r'\b\d{6}\b')
    for i, line in enumerate(lines):
        if pincode_regex.search(line):
            context_lines = [l.strip() for l in lines[max(0, i-4):i+3] if l.strip() and len(l) > 2]
            if len(context_lines) > 2:
                full_address = ", ".join(context_lines)
                if len(full_address) < 300:
                    addresses.add(re.sub(r'\s+', ' ', full_address))
    return list(addresses) if addresses else ['No address available']


def extract_registration_numbers(text):
    found = set()
    for rx in STRICT_REGNO_REGEXES:
        for m in rx.findall(text): found.add(m.upper())
    for match in KEYWORD_REGNO_REGEX.finditer(text):
        found.add(match.group(2).upper().strip())
    return list(found)


def search_company_urls(query, max_results=50):
    urls = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                if r and r.get("href"): urls.append(r["href"])
    except Exception as e:
        print(f"[ERROR] DuckDuckGo search failed: {e}")
    return list(dict.fromkeys(urls))

def analyze_site(driver, url, company_name):
    html = fetch_html_enhanced(driver, url)
    if not html: return None
    soup = BeautifulSoup(html, 'html.parser')
    text = soup.get_text()
    title_tag = soup.title.string.strip() if soup.title and soup.title.string else ''
    return {
        'url': url, 'title': title_tag,
        'emails': extract_emails(text),
        'phones': extract_phones(text),
        'social_links': extract_social_links(soup, company_name),
        'addresses': extract_addresses(soup),
        'registration_numbers': extract_registration_numbers(text)
    }

def discover_internal_links(driver, base_url):
    html = fetch_html_enhanced(driver, base_url)
    if not html: return set()
    soup = BeautifulSoup(html, 'html.parser')
    discovered_urls = set()
    try:
        base_domain = tldextract.extract(base_url).registered_domain
    except Exception:
        return set()
    keywords = ['contact', 'about', 'legal', 'press', 'imprint', 'locations', 'support', 'media', 'investor', 'career', 'team', 'privacy', 'terms', 'service']
    for a in soup.find_all('a', href=True):
        href = a.get('href', '')
        full_url = urljoin(base_url, href)
        try:
            if tldextract.extract(full_url).registered_domain != base_domain:
                continue
        except Exception:
            continue
        if any(keyword in full_url.lower() for keyword in keywords) or any(keyword in a.get_text(strip=True).lower() for keyword in keywords):
            if not re.search(r'\.(pdf|jpg|png|svg|zip|mailto)$', full_url.lower()):
                 discovered_urls.add(full_url)
    return discovered_urls

def extract_company_details_from_search(company_name):
    details = {'founder_name': None, 'founded_year': None, 'revenue': None}
    queries = {
        'founder_name': f'"{company_name}" founder OR "founded by"',
        'founded_year': f'"{company_name}" founded year OR "established in"',
        'revenue': f'"{company_name}" revenue'
    }

    try:
        with DDGS() as ddgs:
            for key, query in queries.items():
                if details[key]: continue 
                print(f"[INFO] Searching for '{key}' with query: {query}")
                results = list(ddgs.text(query, max_results=5))
                for r in results:
                    snippet = r.get('body', '')
                    if key == 'founded_year':
                        match = re.search(r'\b(founded|established)\b.*(\d{4})', snippet, re.IGNORECASE)
                        if match:
                            details[key] = match.group(2)
                            break
                    elif key == 'founder_name':
                        match = re.search(r'founded by ([\w\s,]+)', snippet, re.IGNORECASE)
                        if match:
                            details[key] = re.split(r'\.|\s*in\s\d{4}', match.group(1))[0].strip()
                            break
                    elif key == 'revenue':
                        match = re.search(r'(\$[\d,.]+\s*(billion|million)|₹[\d,.]+\s*(crore|lakh))', snippet, re.IGNORECASE)
                        if match:
                            details[key] = match.group(1)
                            break
    except Exception as e:
        print(f"[ERROR] during external detail extraction: {e}")
    
    return details