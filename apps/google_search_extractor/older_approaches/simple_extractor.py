# import os
# import re
# import time
# import requests
# from bs4 import BeautifulSoup
# from urllib.parse import urljoin
# from dotenv import load_dotenv
# from datetime import datetime
# import phonenumbers

# load_dotenv()
# GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
# GOOGLE_CX = os.getenv('GOOGLE_CX')


# EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', re.I)


# def google_search(query, num=10):
#     if not GOOGLE_API_KEY or not GOOGLE_CX:
#         raise RuntimeError('Set GOOGLE_API_KEY and GOOGLE_CX in environment')
#     params = {
#         'key': GOOGLE_API_KEY,
#         'cx': GOOGLE_CX,
#         'q': query,
#         'num': min(10, num)
#     }
#     r = requests.get('https://www.googleapis.com/customsearch/v1', params=params, timeout=15)
#     r.raise_for_status()
#     data = r.json()
#     items = data.get('items', [])
#     return [it.get('link') for it in items]

# def fetch_html(url):
#     headers = {'User-Agent': 'Mozilla/5.0 (compatible; ContactBot/1.0)'}
#     try:
#         r = requests.get(url, headers=headers, timeout=15)
#         r.raise_for_status()
#         return r.text
#     except Exception as e:
#         print('Fetch failed', url, e)
#         return ''
    
# def extract_contacts(html, base_url=None):
#     soup = BeautifulSoup(html, 'lxml')
#     text = soup.get_text(' ', strip=True)
#     emails = set(EMAIL_RE.findall(text))


#     # phones using phonenumbers
#     phones = set()
#     for match in phonenumbers.PhoneNumberMatcher(text, 'IN'):
#         phones.add(phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164))


#     social = {}
#     for a in soup.find_all('a', href=True):
#         href = a['href']
#         if 'facebook.com' in href:
#             social.setdefault('facebook', set()).add(urljoin(base_url or '', href))
#         if 'linkedin.com' in href:
#             social.setdefault('linkedin', set()).add(urljoin(base_url or '', href))
#         if 'instagram.com' in href:
#             social.setdefault('instagram', set()).add(urljoin(base_url or '', href))
#         if 'twitter.com' in href:
#             social.setdefault('twitter', set()).add(urljoin(base_url or '', href))
#         if 'wa.me' in href or 'whatsapp' in href:
#             social.setdefault('whatsapp', set()).add(urljoin(base_url or '', href))


#     addresses = set()
#     addr_tag = soup.find('address')
#     if addr_tag:
#         addresses.add(addr_tag.get_text(' ', strip=True))
#     for tag in soup.find_all(['p', 'div', 'section']):
#         txt = tag.get_text(' ', strip=True).lower()
#         if 'address' in txt or 'contact' in txt or 'location' in txt:
#             if 20 < len(txt) < 500:
#                 addresses.add(tag.get_text(' ', strip=True))


#     return {
#         'emails': list(emails),
#         'phones': list(phones),
#         'addresses': list(addresses),
#         'social': {k: list(v) for k, v in social.items()}
#     }

# def run_keyword_extract(keyword, max_urls=10, delay_between_requests=1):
#     results = []
#     urls = google_search(keyword, num=max_urls)
#     for url in urls:
#         time.sleep(delay_between_requests)
#         html = fetch_html(url)
#         if not html:
#             continue
#         data = extract_contacts(html, base_url=url)
#         data['url'] = url
#         data['fetched_at'] = datetime.utcnow().isoformat()
#         results.append(data)
#     return results


#  =================================================


# # simple_extractor.py
# import os
# import re
# import time
# import requests
# from bs4 import BeautifulSoup
# from urllib.parse import urljoin
# from datetime import datetime
# import phonenumbers
# from dotenv import load_dotenv

# load_dotenv()  # loads .env file

# GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
# GOOGLE_CX = os.getenv('GOOGLE_CX')

# EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', re.I)

# def google_search(query, num=10, start=1):
#     if not GOOGLE_API_KEY or not GOOGLE_CX:
#         raise RuntimeError('Set GOOGLE_API_KEY and GOOGLE_CX in environment')
    
#     params = {
#         'key': GOOGLE_API_KEY,
#         'cx': GOOGLE_CX,
#         'q': query,
#         'num': min(10, num),  # Google API allows max 10 per request
#         'start': start
#     }
#     r = requests.get('https://www.googleapis.com/customsearch/v1', params=params, timeout=15)
#     r.raise_for_status()
#     data = r.json()
#     items = data.get('items', [])
#     return [it.get('link') for it in items]

# def fetch_html(url):
#     headers = {'User-Agent': 'Mozilla/5.0 (compatible; ContactBot/1.0)'}
#     try:
#         r = requests.get(url, headers=headers, timeout=15)
#         r.raise_for_status()
#         return r.text
#     except Exception as e:
#         print('Fetch failed', url, e)
#         return ''

# def extract_contacts(html, base_url=None):
#     soup = BeautifulSoup(html, 'lxml')
#     text = soup.get_text(' ', strip=True)
    
#     emails = set(EMAIL_RE.findall(text))

#     phones = set()
#     for match in phonenumbers.PhoneNumberMatcher(text, 'IN'):
#         phones.add(phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164))

#     social = {}
#     for a in soup.find_all('a', href=True):
#         href = a['href']
#         if 'facebook.com' in href:
#             social.setdefault('facebook', set()).add(urljoin(base_url or '', href))
#         if 'linkedin.com' in href:
#             social.setdefault('linkedin', set()).add(urljoin(base_url or '', href))
#         if 'instagram.com' in href:
#             social.setdefault('instagram', set()).add(urljoin(base_url or '', href))
#         if 'twitter.com' in href:
#             social.setdefault('twitter', set()).add(urljoin(base_url or '', href))
#         if 'wa.me' in href or 'whatsapp' in href:
#             social.setdefault('whatsapp', set()).add(urljoin(base_url or '', href))

#     addresses = set()
#     addr_tag = soup.find('address')
#     if addr_tag:
#         addresses.add(addr_tag.get_text(' ', strip=True))
#     for tag in soup.find_all(['p', 'div', 'section']):
#         txt = tag.get_text(' ', strip=True).lower()
#         if 'address' in txt or 'contact' in txt or 'location' in txt:
#             if 20 < len(txt) < 500:
#                 addresses.add(tag.get_text(' ', strip=True))

#     return {
#         'emails': list(emails),
#         'phones': list(phones),
#         'addresses': list(addresses),
#         'social': {k: list(v) for k, v in social.items()}
#     }

# def run_keyword_extract(keyword, max_urls=20, delay_between_requests=1):
#     results = []
#     fetched_urls = set()
#     start_index = 1

#     while len(fetched_urls) < max_urls:
#         remaining = max_urls - len(fetched_urls)
#         try:
#             urls = google_search(keyword, num=min(10, remaining), start=start_index)
#         except Exception as e:
#             print('Google search failed:', e)
#             break

#         if not urls:
#             break  # no more results

#         for url in urls:
#             if url not in fetched_urls:
#                 fetched_urls.add(url)
#                 html = fetch_html(url)
#                 if html:
#                     data = extract_contacts(html, base_url=url)
#                     data['url'] = url
#                     data['fetched_at'] = datetime.utcnow().isoformat()
#                     results.append(data)

#         start_index += 10  # move to next page of results
#         time.sleep(delay_between_requests)

#     return results

# # --------- Example usage ---------
# if __name__ == "__main__":
#     keyword = input("Enter keyword to search: ")
#     max_urls = int(input("Maximum URLs to fetch: "))
#     print(f"Fetching results for '{keyword}'...")
#     data = run_keyword_extract(keyword, max_urls=max_urls)
#     print(f"\nTotal URLs fetched: {len(data)}\n")
#     for d in data:
#         print(f"URL: {d['url']}")
#         print(f"Emails: {d['emails']}")
#         print(f"Phones: {d['phones']}")
#         print(f"Addresses: {d['addresses']}")
#         print(f"Social: {d['social']}")
#         print("-"*60)


# simple_extractor_tabular.py
import os
import re
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime
import phonenumbers
from dotenv import load_dotenv
import pandas as pd

load_dotenv()

GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
GOOGLE_CX = os.getenv('GOOGLE_CX')

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', re.I)

def google_search(query, num=10, start=1):
    if not GOOGLE_API_KEY or not GOOGLE_CX:
        raise RuntimeError('Set GOOGLE_API_KEY and GOOGLE_CX in environment')
    params = {
        'key': GOOGLE_API_KEY,
        'cx': GOOGLE_CX,
        'q': query,
        'num': min(10, num),
        'start': start
    }
    r = requests.get('https://www.googleapis.com/customsearch/v1', params=params, timeout=15)
    r.raise_for_status()
    data = r.json()
    items = data.get('items', [])
    return [it.get('link') for it in items]

def fetch_html(url):
    headers = {'User-Agent': 'Mozilla/5.0 (compatible; ContactBot/1.0)'}
    try:
        r = requests.get(url, headers=headers, timeout=15)
        r.raise_for_status()
        return r.text
    except Exception as e:
        print('Fetch failed', url, e)
        return ''

def extract_contacts(html, base_url=None):
    soup = BeautifulSoup(html, 'lxml')
    text = soup.get_text(' ', strip=True)

    emails = set(EMAIL_RE.findall(text))

    phones = set()
    for match in phonenumbers.PhoneNumberMatcher(text, 'IN'):
        phones.add(phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.E164))

    social = {}
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'facebook.com' in href:
            social.setdefault('facebook', set()).add(urljoin(base_url or '', href))
        if 'linkedin.com' in href:
            social.setdefault('linkedin', set()).add(urljoin(base_url or '', href))
        if 'instagram.com' in href:
            social.setdefault('instagram', set()).add(urljoin(base_url or '', href))
        if 'twitter.com' in href:
            social.setdefault('twitter', set()).add(urljoin(base_url or '', href))
        if 'wa.me' in href or 'whatsapp' in href:
            social.setdefault('whatsapp', set()).add(urljoin(base_url or '', href))

    addresses = set()
    addr_tag = soup.find('address')
    if addr_tag:
        addresses.add(addr_tag.get_text(' ', strip=True))
    for tag in soup.find_all(['p', 'div', 'section']):
        txt = tag.get_text(' ', strip=True).lower()
        if 'address' in txt or 'contact' in txt or 'location' in txt:
            if 20 < len(txt) < 500:
                addresses.add(tag.get_text(' ', strip=True))

    return {
        'emails': list(emails),
        'phones': list(phones),
        'addresses': list(addresses),
        'social': {k: list(v) for k, v in social.items()}
    }

def run_keyword_extract_tabular(keyword, max_urls=20, delay_between_requests=1):
    fetched_urls = set()
    start_index = 1
    rows = []

    while len(fetched_urls) < max_urls:
        remaining = max_urls - len(fetched_urls)
        try:
            urls = google_search(keyword, num=min(10, remaining), start=start_index)
        except Exception as e:
            print('Google search failed:', e)
            break

        if not urls:
            break

        for url in urls:
            if url not in fetched_urls:
                fetched_urls.add(url)
                html = fetch_html(url)
                if html:
                    data = extract_contacts(html, base_url=url)
                    rows.append({
                        'URL': url,
                        'Emails': ', '.join(data['emails']),
                        'Phones': ', '.join(data['phones']),
                        'Addresses': ', '.join(data['addresses']),
                        'Social Links': ', '.join([f"{k}:{v}" for k,v in data['social'].items()]),
                        'Fetched At': datetime.utcnow().isoformat()
                    })
        start_index += 10
        time.sleep(delay_between_requests)

    df = pd.DataFrame(rows)
    return df

# ----------- Example usage ----------
if __name__ == "__main__":
    keyword = input("Enter keyword to search: ")
    max_urls = int(input("Maximum URLs to fetch: "))
    print(f"\nFetching results for '{keyword}'...")
    df = run_keyword_extract_tabular(keyword, max_urls=max_urls)
    print("\nResults in tabular format:\n")
    print(df.to_string(index=False))

    # Optional: Save to CSV
    csv_file = f"{keyword.replace(' ', '_')}_contacts.csv"
    df.to_csv(csv_file, index=False)
    print(f"\nSaved results to {csv_file}")
