from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
import requests
import re
from django.utils import timezone
from apps.leads.models import ScrapeJob, SearchHistory
def scrape_gmb(query, job_id, keyword=None):
    driver = None
    try:
        # Browser Setup
        options = webdriver.ChromeOptions()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36")
        options.add_argument("--lang=en-US")

        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
        wait = WebDriverWait(driver, 45) 
        
        WEBHOOK_URL = "http://127.0.0.1:8000/api/receive-lead/"

        # Navigate to Google Maps
        search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"
        driver.get(search_url)
        print(f"Job {job_id}: Navigated to: {search_url}")

        # Handle Cookie Consent Pop-up
        try:
            reject_button = wait.until(EC.element_to_be_clickable((By.XPATH, '//form[contains(@action, "consent")]//button')))
            reject_button.click()
            time.sleep(3)
        except (TimeoutException, NoSuchElementException):
            print(f"Job {job_id}: No consent pop-up found. Continuing...")

        # Robust Scrolling Logic
        results_panel = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[role="feed"]')))
        last_height = driver.execute_script("return arguments[0].scrollHeight", results_panel)
        patience_counter = 0
        max_patience = 8

        while True:
            driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", results_panel)
            time.sleep(4)
            new_height = driver.execute_script("return arguments[0].scrollHeight", results_panel)
            if "You've reached the end of the list." in driver.page_source:
                print(f"Job {job_id}: Google's 'end of list' message found. Stopping scroll.")
                break
            if new_height == last_height:
                patience_counter += 1
                if patience_counter >= max_patience:
                    print(f"Job {job_id}: Scroll height is stable. Assuming all results are loaded.")
                    break
            else:
                last_height = new_height
                patience_counter = 0

        # Extract Business URLs
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        links = soup.select('div[role="feed"] a[href*="/maps/place/"]') 
        unique_urls = list(dict.fromkeys([link['href'] for link in links if link.get('href')]))
        print(f"Job {job_id}: Found a total of {len(unique_urls)} unique business links.")

        # Scrape Details and Send via Webhook
        scraped_count = 0
        for url in unique_urls:
            try:
                driver.get(url)
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'h1')))
                page_soup = BeautifulSoup(driver.page_source, 'html.parser')

                name = page_soup.select_one('h1').text.strip() if page_soup.select_one('h1') else 'N/A'
                address = page_soup.select_one('button[data-item-id="address"] .Io6YTe').text.strip() if page_soup.select_one('button[data-item-id="address"] .Io6YTe') else 'N/A'
                phone_number = page_soup.select_one('button[data-item-id*="phone"] .Io6YTe').text.strip() if page_soup.select_one('button[data-item-id*="phone"] .Io6YTe') else 'N/A'
                
                # Email extraction
                email = 'N/A'
                website_element = page_soup.select_one('a[data-item-id="authority"] .Io6YTe')
                website = website_element.text.strip() if website_element else 'N/A'
                
                # Try to find email on the website if available
                if website and website != 'N/A':
                    try:
                        email = extract_email_from_website(driver, website)
                    except Exception as e:
                        print(f"Could not extract email from {website}: {e}")
                        email = 'N/A'
                
                rating_review_text = page_soup.select_one('div.F7nice').text.strip() if page_soup.select_one('div.F7nice') else ''
                rating = rating_review_text.split(' ')[0] if rating_review_text else 'N/A'

                if name and name != 'N/A':
                    lead_data_to_send = {
                        'business_leads_name': name,
                        'business_leads_address': address,
                        'business_leads_phone_number': phone_number,
                        'business_leads_email': email,
                        'business_leads_website': website,
                        'business_leads_rating': rating,
                        'business_leads_keyword': keyword or query,
                        # Job ID add karo
                        'job_id': job_id
                    }
                    
                    response = requests.post(
                        WEBHOOK_URL, 
                        json=lead_data_to_send,
                        headers={'Content-Type': 'application/json'},
                        timeout=10
                    )
                    
                    if response.status_code == 200:
                        print(f"[WEBHOOK SENT] Job {job_id}: {name}")
                        scraped_count += 1
                    else:
                        print(f"[WEBHOOK FAILED] Job {job_id}: {name}. Status: {response.status_code}")
                        
            except Exception as e:
                print(f"Job {job_id}: Could not scrape details for URL: {url}. Error: {e}")
                continue
        
        print(f"Job {job_id}: Successfully scraped {scraped_count} leads.")
        
        # CALCULATE STORAGE SIZE AND UPDATE SEARCH HISTORY
        update_storage_and_history(job_id, query, keyword or query, scraped_count)
    
    except Exception as e:
        print(f"A critical error occurred in scraping job {job_id}: {e}")
        # Update job status to failed
        try:
            job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
            job.scrape_jobs_status = 'FAILED'
            job.scrape_jobs_updated_at = timezone.now()
            job.save()
            print(f"Job {job_id} status updated to FAILED.")
        except ScrapeJob.DoesNotExist:
            print(f"CRITICAL ERROR: Could not find job {job_id} to update its status.")

    finally:
        # Cleanup and Final Status Update
        if driver:
            driver.quit()
        
        print(f"Scraping job {job_id} has finished. Updating status in database.")
        try:
            job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
            # Only update if not already failed
            if job.scrape_jobs_status != 'FAILED':
                job.scrape_jobs_status = 'COMPLETED'
                job.scrape_jobs_updated_at = timezone.now()
                job.save()
                print(f"Job {job_id} status successfully updated to COMPLETED.")
        except ScrapeJob.DoesNotExist:
            print(f"CRITICAL ERROR: Could not find job {job_id} to update its status.")

def extract_email_from_website(driver, website_url):
    """Extract email from business website"""
    try:
        if not website_url.startswith('http'):
            website_url = 'https://' + website_url
        
        driver.get(website_url)
        time.sleep(2)  # Wait for page to load
        
        page_source = driver.page_source
        
        # Common email patterns
        email_patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            r'mailto:([A-Za-z0-9._%+-]+@[A-Za-z00-9.-]+\.[A-Z|a-z]{2,})'
        ]
        
        for pattern in email_patterns:
            emails = re.findall(pattern, page_source)
            if emails:
                return emails[0]  # Return first found email
        
        return 'N/A'
    except Exception as e:
        print(f"Error extracting email from {website_url}: {e}")
        return 'N/A'

# Storage Calculation and Search History Update
def update_storage_and_history(job_id, query, keyword, result_count):
    """Calculate storage size and update search history"""
    try:
        # Calculate approximate storage size (in bytes)
        storage_size = result_count * 1500  # 1.5KB per lead
        
        # Update ScrapeJob with storage size
        job = ScrapeJob.objects.get(scrape_jobs_unique_id=job_id)
        job.scrape_jobs_storage_size = storage_size
        
        # Don't mark as completed immediately, let the job run for some time to collect more data
        time_elapsed = (timezone.now() - job.scrape_jobs_created_at).total_seconds()
        
        # Only mark as completed if we have good amount of data OR enough time has passed
        if (result_count >= 10) or (time_elapsed > 120):  # 10 leads OR 2 minutes
            if job.scrape_jobs_status == 'RUNNING':
                job.scrape_jobs_status = 'COMPLETED'
                job.scrape_jobs_updated_at = timezone.now()
                print(f"Job {job_id} marked as COMPLETED with {result_count} leads after {time_elapsed} seconds")
        
        job.save()
        
        # Create or update SearchHistory
        search_history, created = SearchHistory.objects.update_or_create(
            search_history_query=query,
            search_history_keyword=keyword,
            search_history_is_active=True,
            search_history_is_deleted=False,
            defaults={
                'search_history_result_count': result_count,
                'search_history_storage_size': storage_size,
                'search_history_updated_at': timezone.now()
            }
        )
        
        print(f"Storage updated for job {job_id}: {storage_size} bytes, {result_count} results, elapsed: {time_elapsed}s")
        
    except Exception as e:
        print(f"Error updating storage and history for job {job_id}: {e}")