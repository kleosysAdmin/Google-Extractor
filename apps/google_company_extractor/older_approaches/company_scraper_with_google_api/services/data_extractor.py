# company_scraper/services/data_extractor.py
from ..scrapers.enhanced_website_scraper import EnhancedWebsiteScraper
from .google_search import GoogleSearchService
import time
from urllib.parse import urlparse
import re

class CompanyDataExtractor:
    def __init__(self):
        self.google_search = GoogleSearchService()
        self.website_scraper = EnhancedWebsiteScraper()
    
    def extract_company_data(self, company_name):
        """Deep data extraction focusing on legal and official information"""
        print(f"Starting deep data extraction for: {company_name}")
        
        # Step 1: Comprehensive search
        search_results = self.google_search.search_company(company_name)
        print(f"Found {len(search_results)} search results")
        
        if not search_results:
            return {
                'error': 'No information found for the company. Please try a different search term.',
                'company_name': company_name,
                'search_results': []
            }
        
        # Step 2: Extract and prioritize websites
        websites_to_scrape = self._prioritize_websites(search_results, company_name)
        print(f"Prioritized {len(websites_to_scrape)} websites for deep scraping")
        
        # Step 3: Deep scrape each website
        all_scraped_data = []
        official_website = None
        legal_company_name = None
        
        for website in websites_to_scrape:
            print(f"Deep scraping: {website}")
            scraped_data = self.website_scraper.scrape_website_deep(website, company_name)
            
            if scraped_data['status'] == 'success':
                all_scraped_data.append(scraped_data)
                
                # Identify official website and legal name
                if not official_website and self._is_likely_official_website(website, company_name):
                    official_website = website
                
                if not legal_company_name and scraped_data['legal_name']:
                    legal_company_name = scraped_data['legal_name']
            
            time.sleep(2)  # Be respectful to servers
        
        # Step 4: Consolidate with strict filtering
        consolidated_data = self._consolidate_deep_data(all_scraped_data, company_name, legal_company_name)
        consolidated_data['official_website'] = official_website
        consolidated_data['legal_name'] = legal_company_name or company_name
        consolidated_data['search_results'] = search_results
        consolidated_data['scraped_websites'] = [data['url'] for data in all_scraped_data]
        consolidated_data['data_quality_score'] = self._calculate_overall_quality(consolidated_data)
        
        return consolidated_data
    
    def _prioritize_websites(self, search_results, company_name):
        """Prioritize websites for deep scraping"""
        prioritized = []
        
        # Categorize websites by priority
        high_priority = []
        medium_priority = []
        low_priority = []
        
        for result in search_results:
            domain = self.website_scraper.get_domain_from_url(result['link'])
            
            # High priority: Official and legal sources
            if any(source in domain for source in ['mca.gov.in', 'zaubacorp.com', 'tofler.in']):
                high_priority.append(result['link'])
            
            # Medium priority: Wikipedia, LinkedIn, official websites
            elif any(source in domain for source in ['wikipedia.org', 'linkedin.com']):
                medium_priority.append(result['link'])
            
            # Low priority: Other sources
            else:
                low_priority.append(result['link'])
        
        # Combine with limits
        prioritized.extend(high_priority[:5])  # All high priority
        prioritized.extend(medium_priority[:5])  # Up to 5 medium
        prioritized.extend(low_priority[:3])  # Up to 3 low
        
        return prioritized
    
    def _is_likely_official_website(self, url, company_name):
        """Enhanced official website detection"""
        domain = urlparse(url).netloc.lower()
        company_words = [word.lower() for word in company_name.split() if len(word) > 3]
        
        # Check for exact company name in domain
        for word in company_words:
            if word in domain:
                return True
        
        # Official domain indicators
        official_indicators = ['.com', '.in', '.org', '.co.in', '.net']
        return any(indicator in domain for indicator in official_indicators)
    
    def _consolidate_deep_data(self, all_scraped_data, search_keyword, legal_name):
        """Consolidate data with strict validation"""
        consolidated = {
            'company_name': legal_name or search_keyword,
            'search_keyword': search_keyword,
            'emails': set(),
            'phone_numbers': set(),
            'addresses': set(),
            'founders': set(),
            'social_media_links': {},
            'cin_number': None,
            'registration_number': None,
            'founded_year': None,
            'industry_type': None,
            'financial_info': {},
        }
        
        # Sort by data quality
        quality_sorted = sorted(
            [data for data in all_scraped_data if data['status'] == 'success'],
            key=lambda x: x.get('data_quality', 0),
            reverse=True
        )
        
        for data in quality_sorted:
            # Only add professional emails
            professional_emails = [email for email in data['emails'] 
                                 if self._is_professional_email(email)]
            consolidated['emails'].update(professional_emails)
            
            # Only add valid phone numbers
            valid_phones = [phone for phone in data['phone_numbers'] 
                          if self._is_valid_phone(phone)]
            consolidated['phone_numbers'].update(valid_phones)
            
            # Only add complete addresses
            consolidated['addresses'].update(data['addresses'])
            
            # Only add validated founders
            valid_founders = [founder for founder in data['founders'] 
                            if self._is_valid_person_name(founder)]
            consolidated['founders'].update(valid_founders)
            
            # Social links - only if verified
            for platform, link in data['social_media_links'].items():
                if platform not in consolidated['social_media_links']:
                    consolidated['social_media_links'][platform] = link
            
            # Critical data - take from highest quality source
            if not consolidated['cin_number'] and data['cin_number']:
                consolidated['cin_number'] = data['cin_number']
            
            if not consolidated['registration_number'] and data['registration_number']:
                consolidated['registration_number'] = data['registration_number']
            
            if not consolidated['founded_year'] and data['founded_year']:
                consolidated['founded_year'] = data['founded_year']
            
            if not consolidated['industry_type'] and data['industry_type']:
                consolidated['industry_type'] = data['industry_type']
        
        # Convert sets to lists with limits
        consolidated['emails'] = list(consolidated['emails'])[:5]
        consolidated['phone_numbers'] = list(consolidated['phone_numbers'])[:3]
        consolidated['addresses'] = list(consolidated['addresses'])[:2]
        consolidated['founders'] = list(consolidated['founders'])[:10]
        
        return consolidated
    
    def _is_professional_email(self, email):
        """Check if email is professional (not personal)"""
        personal_domains = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'rediffmail.com']
        email_domain = email.split('@')[-1].lower()
        return email_domain not in personal_domains
    
    def _is_valid_phone(self, phone):
        """Validate phone number"""
        clean_phone = re.sub(r'[^\d+]', '', phone)
        return 10 <= len(clean_phone) <= 15
    
    def _is_valid_person_name(self, name):
        """Validate person name"""
        return (name and 
                3 <= len(name) <= 50 and 
                ' ' in name and
                not any(word in name.lower() for word in ['company', 'limited', 'pvt', 'ltd']))
    
    def _calculate_overall_quality(self, data):
        """Calculate overall data quality score"""
        score = 0
        if data['cin_number']:
            score += 40
        if data['addresses']:
            score += 25
        if data['emails']:
            score += 15
        if data['phone_numbers']:
            score += 10
        if data['founders']:
            score += 10
        return min(score, 100)