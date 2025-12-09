from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
from apps.leads.models import BusinessLead

def scrape_gmb(query):
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")

    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 10)

    search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"
    driver.get(search_url)

    try:
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[role="feed"]')))        
        scrollable_div = driver.find_element(By.CSS_SELECTOR, 'div[role="feed"]')
        for _ in range(5):
            driver.execute_script('arguments[0].scrollTop = arguments[0].scrollHeight', scrollable_div)
            time.sleep(2)

    except Exception as e:
        print(f"Error finding feed: {e}")
        driver.quit()
        return

    soup = BeautifulSoup(driver.page_source, 'html.parser')
    results_div = soup.find('div', {'role': 'feed'})
    if not results_div:
        print("Could not find results feed.")
        driver.quit()
        return
        
    links = results_div.find_all('a', class_='hfpxzc')
    urls_to_visit = [link['href'] for link in links if link.get('href')]
    
    print(f"Found {len(urls_to_visit)} business links.")

    for url in urls_to_visit:
        driver.get(url)
        time.sleep(3)

        page_soup = BeautifulSoup(driver.page_source, 'html.parser')

        name_selector = 'h1.DUwDvf'
        address_selector = 'button[data-item-id="address"] .Io6YTe'
        phone_selector = 'button[data-item-id*="phone"] .Io6YTe'
        website_selector = 'a[data-item-id="authority"] .Io6YTe'
        rating_selector = 'div.F7nice > span > span[aria-hidden="true"]'
        reviews_count_selector = 'div.F7nice > span.jANrlb > button'
        
        name = page_soup.select_one(name_selector).text.strip() if page_soup.select_one(name_selector) else 'N/A'
        address = page_soup.select_one(address_selector).text.strip() if page_soup.select_one(address_selector) else 'N/A'
        phone_number = page_soup.select_one(phone_selector).text.strip() if page_soup.select_one(phone_selector) else 'N/A'
        website = page_soup.select_one(website_selector).text.strip() if page_soup.select_one(website_selector) else 'N/A'
        rating = page_soup.select_one(rating_selector).text.strip() if page_soup.select_one(rating_selector) else 'N/A'
        reviews_text = page_soup.select_one(reviews_count_selector).text.strip() if page_soup.select_one(reviews_count_selector) else 'N/A'

        print(f"Name: {name}, Address: {address}, Phone: {phone_number}, Website: {website}, Rating: {rating}, Reviews: {reviews_text}")

        if name and name != 'N/A':
            lead, created = BusinessLead.objects.get_or_create(
                name=name,
                defaults={
                    'address': address,
                    'phone_number': phone_number,
                    'website': website,
                    'rating': rating,
                    'reviews': reviews_text,
                }
            )
            if created:
                print(f"Saved new lead: {name}")
            else:
                lead.address = address
                lead.phone_number = phone_number
                lead.website = website
                lead.rating = rating
                lead.reviews = reviews_text
                lead.save()
                print(f"Updated lead: {name}")

    driver.quit()