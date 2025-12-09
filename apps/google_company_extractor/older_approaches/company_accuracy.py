import re
import json
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, quote
 
# ==============================
# CONFIGURATION
# ==============================
SCRAPER_API_KEY = "6f67a61ea518fd10236aae7a5b65a32d"
 
 
def get_scraper_api_url(target_url: str) -> str:
    return f"https://api.scraperapi.com/?api_key={SCRAPER_API_KEY}&url={quote(target_url)}"
 
 
def safe_request(url, retries=3, timeout=25):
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
# 1. FIND OFFICIAL WEBSITE
# ==============================
def find_official_website(company_name: str):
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
# 2. SCRAPE OFFICIAL WEBSITE
# ==============================
def clean_phone_numbers(phone_list):
    cleaned = set()
    for ph in phone_list:
        ph = re.sub(r"[^\d+]", "", ph)
        if 8 <= len(ph) <= 15:
            cleaned.add(ph)
    return list(cleaned)
 
 
def extract_social_links(soup, base_url):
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
 
def extract_address_from_text(text):
    """
    Extracts the most likely postal address (with pincode and city/state)
    and removes extra irrelevant website content.
    """
    text = re.sub(r"\s+", " ", text)  # Normalize spaces
    addresses = []
 
    # Regex to find Indian-style addresses ending with a pincode (5–6 digits)
    pattern = re.compile(
        r"([A-Za-z0-9\s,.\-/#()]+,\s*[A-Za-z\s]+,\s*[A-Za-z\s]+,\s*\d{6})",
        re.IGNORECASE
    )
 
    for match in pattern.finditer(text):
        addr = match.group(1).strip()
 
        # Filter out junk (too short or no commas)
        if len(addr) < 25 or addr.count(",") < 3:
            continue
 
        # Remove unwanted starting phrases like "Subscribe", "Get latest updates", etc.
        addr = re.sub(
            r"^(?:Get the latest.*?|Subscribe.*?|Contact.*?|Form.*?|Demo.*?|Eta Marketing Solution.*?)\s+",
            "",
            addr,
            flags=re.IGNORECASE
        )
 
        # Clean multiple commas/spaces
        addr = re.sub(r"\s*,\s*", ", ", addr)
        addr = re.sub(r"\s{2,}", " ", addr)
        addr = addr.strip(" ,.")
 
        addresses.append(addr)
 
    # Deduplicate similar ones and keep longest (most complete) address
    unique = sorted(set(addresses), key=len, reverse=True)
    if unique:
        # Optional: prioritize the one with a pincode
        pincode_addrs = [a for a in unique if re.search(r"\b\d{6}\b", a)]
        if pincode_addrs:
            return [pincode_addrs[0]]
        return [unique[0]]
    return []
 
 
 
 
def extract_from_page(soup, base_url):
    text = soup.get_text(separator=" ")
    emails = list(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)))
    phones = clean_phone_numbers(re.findall(r"(?:\+?\d[\d\s\-\(\)]{6,}\d)", text))
    addresses = extract_address_from_text(text)
    address = addresses[0] if addresses else None
 
 
    return {
        "emails": emails,
        "phones": phones,
        "address": address,
        "social_links": extract_social_links(soup, base_url)
    }
 
 
def extract_from_official_website(url, depth=1):
    result = {
        "emails": set(),
        "phones": set(),
        "addresses": set(),
        "social_links": {"linkedin": [], "twitter": [], "facebook": [], "instagram": [], "youtube": [], "other": []}
    }
    try:
        print(f"[INFO] Scraping main website: {url}")
        resp = safe_request(get_scraper_api_url(url))
        soup = BeautifulSoup(resp.text, "html.parser")
 
        with open("website.html",'w',encoding='utf-8') as f:
            f.write(soup.prettify())
 
        data = extract_from_page(soup, url)
        result["emails"].update(data["emails"])
        result["phones"].update(data["phones"])
        if data["address"]:
            result["addresses"].add(data["address"])
        for k in result["social_links"]:
            result["social_links"][k].extend(data["social_links"][k])
 
        internal_links = [
            urljoin(url, a["href"]) for a in soup.find_all("a", href=True)
            if any(w in a["href"].lower() for w in ["contact", "about", "team", "support", "reach"])
        ]
        for link in internal_links[:depth * 10]:
            print(f"[INFO] Visiting: {link}")
            try:
                sub_resp = safe_request(get_scraper_api_url(link))
                sub_soup = BeautifulSoup(sub_resp.text, "html.parser")
               
                with open("webiste_page.html","w",encoding='utf-8') as f:
                    f.write(sub_soup.prettify())
 
                sub_data = extract_from_page(sub_soup, link)
                result["emails"].update(sub_data["emails"])
                result["phones"].update(sub_data["phones"])
                if sub_data["address"]:
                    result["addresses"].add(sub_data["address"])
                for k in result["social_links"]:
                    result["social_links"][k].extend(sub_data["social_links"][k])
                time.sleep(1)
            except Exception as e:
                print(f"[WARN] Failed {link}: {e}")
    except Exception as e:
        print(f"[ERROR] Website scraping failed: {e}")
    result["emails"] = list(result["emails"])
    result["phones"] = list(result["phones"])
    result["addresses"] = list(result["addresses"])
    for k in result["social_links"]:
        result["social_links"][k] = list(set(result["social_links"][k]))
    return result
 
 
# ==============================
# 3. ZAUBACORP SCRAPER (ENHANCED)
# ==============================
def clean_company_name_for_search(name):
    words = [w for w in name.split() if w.lower() not in
             ["private", "pvt", "ltd", "limited", "inc", "llp", "corp", "company"]]
    cleaned = " ".join(words).strip()
    print(f"[INFO] Cleaned company name for ZaubaCorp search: {cleaned}")
    return cleaned
 
 
def is_company_name_match(found, search):
    f, s = found.lower(), search.lower()
    for w in ["private", "pvt", "ltd", "limited", "inc", "corp"]:
        f = f.replace(w, "")
        s = s.replace(w, "")
    return len(set(f.split()) & set(s.split())) / len(set(s.split())) > 0.6
 
 
def extract_zauba_company_details(soup):
    details = {
        "cin_number": None,
        "email": None,
        "registered_address": None,
        "Founded_year": None,
        "directors": [],
        "other_details": {}
    }
 
    text = soup.get_text(separator=" ")
 
    # Extract CIN number
    cin = re.search(r"CIN\s*[:\-]?\s*([A-Z0-9]+)", text)
    if cin:
        details["cin_number"] = cin.group(1)
 
    # Extract email (handles cases like 'Email address - example@gmail.com.')
    email_match = re.search(
        r"Email\s*(?:Address)?\s*[-–—:]*\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        text,
        re.IGNORECASE
    )
 
    if email_match:
        email = email_match.group(1).strip()
        # Remove any trailing characters after the domain (like '.' or spaces)
        email = re.split(r"[\s\.;,]", email)[0]
        details["email"] = email
    else:
        details["email"] = None
 
 
 
    # Extract Registered Address
    addr = re.search(
        r"Registered Address[:\-]?\s*(?:of\s+[A-Za-z0-9\s\.,\-&]+?\s+is\s+)?(.+?)(?=Description|Email|CIN|Status|$)",
        text, re.IGNORECASE | re.DOTALL)
    if addr:
        raw_address = re.sub(r"\s+", " ", addr.group(1)).strip()
        cleaned_address = re.sub(r"\b(Current|Active|Present)\b\.?", "", raw_address, flags=re.IGNORECASE).strip()
        details["registered_address"] = cleaned_address
 
    # Extract directors (stops at first '.', handles commas and 'and', cleans suffixes)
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
 
            # Remove company-related or extra trailing text
            d = re.sub(
                r"\b(Pvt|Private|Ltd|Limited|Inc|Llp|Solutions?|It|Company|Corporation|Enterprises?)\b.*",
                "",
                d,
                flags=re.IGNORECASE
            )
 
            # Clean up multiple spaces and punctuation
            d = re.sub(r"\s{2,}", " ", d)  # multiple spaces → one
            d = re.sub(r"[^\w\s]", "", d)  # remove stray dots/commas
            d = d.strip().title()
 
            # Remove duplicate consecutive words like "Sinha Sinha"
            words = d.split()
            deduped = []
            for w in words:
                if not deduped or deduped[-1].lower() != w.lower():
                    deduped.append(w)
            d = " ".join(deduped)
 
            if len(d) > 1:
                directors.append(d)
 
        details["directors"] = directors
 
 
 
 
    # Extract founding year from table
    table = soup.find("table", class_=re.compile("table-striped"))
    if table:
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if len(cells) >= 2 and cells[0] != "Activity":
                details["other_details"][cells[0]] = cells[1]
        if "Date of Incorporation" in details["other_details"]:
            details["Founded_year"] = details["other_details"]["Date of Incorporation"]
 
    return details
 
 
def search_zauba_corp(company_name):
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
# 4. MASTER FUNCTION
# ==============================
# def get_comprehensive_company_data(company_name):
#     print(f"\n[START] Searching data for: {company_name}")
#     start = time.time()
#     website = find_official_website(company_name)
#     website_data = extract_from_official_website(website) if website else {}
#     zauba_data = search_zauba_corp(company_name)
 
#     print(f"[COMPLETE] Took {time.time() - start:.2f} sec")
 
#     result = {
#         "company": company_name,
#         "official_website": website,
#         "website_data": website_data,
#         "zauba_results": zauba_data
#     }
 
#     with open("company_output.json", "w", encoding="utf-8") as f:
#         json.dump(result, f, indent=2, ensure_ascii=False)
 
#     print("company_output.json generated successfully")
#     return result
 
def get_comprehensive_company_data(company_name):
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
 
    # Step 4: Combine all results
    result = {
        "company": company_name,
        "official_company_name": official_company_name,
        "official_website": website,
        "website_data": website_data,
        "zauba_results": zauba_data
    }
 
    with open("company_output.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
 
    print(" company_output.json generated successfully")
    return result
 
# ==============================
# MAIN EXECUTION
# ==============================
if __name__ == "__main__":
    company = "itvedant"
    data = get_comprehensive_company_data(company)
    print(json.dumps(data, indent=2))