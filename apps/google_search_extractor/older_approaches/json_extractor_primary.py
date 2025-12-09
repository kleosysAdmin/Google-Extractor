
# ========================================================================

# This was the very first scrapper script that was made
# The working of the scraper is it fetches all urls and stores in the list and then goes on to each url. In this Approach we did not had the code to extract company name. also The script has no code for switching between selenium and scrapperAPI key for proxies.


# The Script has all the checks that will make it behave like human
#     - Different User-Agents
#     - Delay in making request
#     - Request made with proxy (ScrapperAPI key)


import os
import re
import random
import phonenumbers
from urllib.parse import urljoin, parse_qs, urlparse
from dotenv import load_dotenv
from bs4 import BeautifulSoup
import requests
import time

load_dotenv()

API_KEY = 'fe4567fe146d60059be59ce7a96eb410'

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
]

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', re.I)


def google_search_scrape(query, num_results=40):
    """
    Scrapes Google search results and returns a list of dictionaries,
    each containing the URL, page number, and rank on that page.
    """
    print(f"Starting Google search via ScraperAPI for '{query}'...")
    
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

        google_url = f"https://www.google.com/search?q={query}&start={start_index}&num=10&hl=en"
        scraperapi_url = f'http://api.scraperapi.com?api_key={API_KEY}&url={google_url}'

        try:
            print(f"Requesting page: {page_number} via ScraperAPI...")
            response = requests.get(scraperapi_url, timeout=60)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')
            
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

        except requests.exceptions.RequestException as e:
            print(f"ScraperAPI request failed: {e}. Stopping search.")
            break

    print(f"Google search scrape finished. Found {len(results_found)} unique results.")
    return results_found[:num_results]


def fetch_html(url):
    """
    Fetches the HTML of a single URL using ScraperAPI to avoid being blocked.
    """
    print(f"Fetching {url} via ScraperAPI...")
    
    scraperapi_url = f'http://api.scraperapi.com?api_key={API_KEY}&url={url}'
    
    try:
        response = requests.get(scraperapi_url, timeout=60)
        response.raise_for_status()
        return response.text
    except requests.exceptions.RequestException as e:
        print(f"Fetch failed for {url} via ScraperAPI: {e}")
        return ''


def extract_contacts(html, base_url=None):
    """
    Extracts all instances of contacts from HTML, and extracts the page title.
    """
    soup = BeautifulSoup(html, 'lxml')
    text = soup.get_text(' ', strip=True)
    
    title_tag = soup.find('title')
    header = title_tag.get_text(strip=True) if title_tag else ''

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
        'emails': emails,
        'phones': list(phones),
        'addresses': list(set(addresses)),
        'social': {k: list(set(v)) for k, v in social.items()}
    }