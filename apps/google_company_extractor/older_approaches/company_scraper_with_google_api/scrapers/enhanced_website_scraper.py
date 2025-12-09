# company_scraper/scrapers/enhanced_website_scraper.py
import requests
import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from fake_useragent import UserAgent
import time
import json

class EnhancedWebsiteScraper:
    def __init__(self):
        self.ua = UserAgent()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
    
    def get_domain_from_url(self, url):
        """Extract domain from URL"""
        domain = urlparse(url).netloc.lower()
        return domain.replace('www.', '')
    
    def extract_emails(self, text):
        """Extract email addresses from text with enhanced patterns"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b'
        emails = re.findall(email_pattern, text)
        
        filtered_emails = []
        for email in emails:
            # Filter out example emails and personal domains
            if not any(domain in email.lower() for domain in [
                'example.com', 'domain.com', 'email.com', 
                'gmail.com', 'yahoo.com', 'hotmail.com', 
                'outlook.com', 'rediffmail.com'
            ]):
                if len(email) <= 254:
                    filtered_emails.append(email)
        
        return list(set(filtered_emails))
    
    def extract_phones(self, text):
        """Extract phone numbers with international and Indian formats"""
        phone_patterns = [
            r'\+\d{1,3}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',
            r'\b\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b',
            r'\b\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b',
            r'\b\d{10}\b',
            r'\+91[-.\s]?\d{5}[-.\s]?\d{5}',
            r'\+91[-.\s]?\d{4}[-.\s]?\d{3}[-.\s]?\d{3}',
            r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',
            r'\b\d{4}[-.\s]?\d{3}[-.\s]?\d{3}\b',
            r'\b\d{5}[-.\s]?\d{5}\b',
            r'\(?\d{2,4}\)?[-.\s]?\d{2,4}[-.\s]?\d{2,4}[-.\s]?\d{2,4}',
        ]
        
        phones = []
        for pattern in phone_patterns:
            found = re.findall(pattern, text)
            phones.extend(found)
        
        cleaned_phones = []
        for phone in phones:
            clean_phone = re.sub(r'[^\d+]', '', phone)
            if 10 <= len(clean_phone) <= 15:
                cleaned_phones.append(phone.strip())
        
        return list(set(cleaned_phones))
    
    def extract_exact_addresses(self, text, company_name):
        """Extract only proper, complete addresses"""
        # Enhanced address patterns for Indian addresses
        address_patterns = [
            # Registered office pattern
            r'Registered Office[:\s-]*([A-Za-z0-9\s,.-]+?\d{6})',
            r'Corporate Office[:\s-]*([A-Za-z0-9\s,.-]+?\d{6})',
            r'Registered Address[:\s-]*([A-Za-z0-9\s,.-]+?\d{6})',
            r'Head Office[:\s-]*([A-Za-z0-9\s,.-]+?\d{6})',
            r'Principal Office[:\s-]*([A-Za-z0-9\s,.-]+?\d{6})',
            # Complete address with landmark
            r'\d+[\s\w.,-]+(?:Road|Rd|Street|St|Avenue|Ave|Lane|Ln)[\s\w.,-]+?(?:Near|Opposite|Beside)[\s\w.,-]+?\d{6}',
            # Address with building and floor
            r'\d+(?:st|nd|rd|th)?\s*Floor[,\s]+[A-Za-z0-9\s,.-]+?\d{6}',
            r'Plot No\.?\s*\d+[,\s]+[A-Za-z0-9\s,.-]+?\d{6}',
            r'Building No\.?\s*\d+[,\s]+[A-Za-z0-9\s,.-]+?\d{6}',
            # MCA style address
            r'[A-Za-z0-9\s,.-]+?(?:Mumbai|Delhi|Bangalore|Bengaluru|Chennai|Kolkata|Hyderabad|Pune|Ahmedabad)[,\s]+?\d{6}',
            # Standard Indian address format
            r'\d+[\s\w.,-]+?(?:Sector|Phase|District)[\s\w.,-]+?\d{6}',
        ]
        
        addresses = []
        for pattern in address_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                if isinstance(match, tuple):
                    match = match[0] if match else match
                
                clean_address = ' '.join(match.split())
                if self._is_complete_address(clean_address):
                    addresses.append(clean_address)
        
        return list(set(addresses))
    
    def _is_complete_address(self, address):
        """Validate if address is complete and proper"""
        if len(address) < 25 or len(address) > 300:
            return False
        
        # Must contain number (house/building)
        if not any(char.isdigit() for char in address):
            return False
        
        # Must contain location indicators
        location_indicators = ['road', 'street', 'avenue', 'lane', 'building', 'sector', 'plot', 'floor', 'office']
        if not any(indicator in address.lower() for indicator in location_indicators):
            return False
        
        # Should contain Indian city and pincode
        indian_cities = ['mumbai', 'delhi', 'bangalore', 'bengaluru', 'chennai', 'kolkata', 'hyderabad', 'pune', 'ahmedabad']
        has_city = any(city in address.lower() for city in indian_cities)
        has_pincode = bool(re.search(r'\d{6}', address))
        
        return has_city and has_pincode
    
    def extract_legal_cin_number(self, text):
        """Extract exact CIN number like U46909MH2020PTC351339"""
        cin_patterns = [
            r'[UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}',
            r'CIN\s*[:\-]\s*([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})',
            r'Corporate Identity Number\s*[:\-]\s*([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})',
            r'CIN\s*[:\-]\s*([UL]\d{5}[A-Z]{2}\d{4}[PPLC]{3,4}\d{6})',
            r'Registration Number\s*[:\-]\s*([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})',
            r'Corporate Identification Number\s*[:\-]\s*([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})',
            r'CIN\s*No\.?\s*[:\-]\s*([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})',
        ]
        
        for pattern in cin_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                if isinstance(match, tuple):
                    match = match[0] if match else match
                cin = match.upper().strip()
                # Validate CIN format
                if self._is_valid_cin(cin):
                    return cin
        return None
    
    def _is_valid_cin(self, cin):
        """Validate CIN number format"""
        if not cin or len(cin) != 21:
            return False
        
        pattern = r'^[UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3,4}\d{6}$'
        return bool(re.match(pattern, cin))
    
    def extract_registration_number(self, text):
        """Enhanced registration number extraction"""
        reg_patterns = [
            r'Registration\s*(?:Number|No\.?)\s*[:\-]?\s*([A-Z0-9]{6,20})',
            r'Reg\.?\s*No\.?\s*[:\-]?\s*([A-Z0-9]{6,20})',
            r'Company\s*Registration\s*[:\-]?\s*([A-Z0-9]{6,20})',
            r'Registration\s*Number\s*[:\-]?\s*([A-Z0-9]{6,20})',
            r'INC[.\-\s]*([A-Z0-9]{6,20})',
            r'CORP[.\-\s]*([A-Z0-9]{6,20})',
            r'LLP[.\-\s]*([A-Z0-9]{6,20})',
            r'GST\s*[:\-]?\s*([A-Z0-9]{15})',
            r'PAN\s*[:\-]?\s*([A-Z]{5}\d{4}[A-Z]{1})',
            r'TAN\s*[:\-]?\s*([A-Z]{4}\d{5}[A-Z]{1})',
        ]
        
        for pattern in reg_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                reg = match.group(1) if match.groups() else match.group(0)
                return reg.upper()
        return None
    
    def extract_legal_company_name(self, text, search_keyword):
        """Extract legal company name from documents"""
        name_patterns = [
            r'Company Name[:\s-]+([A-Za-z0-9\s&.,()\-]+?(?:Private Limited|Pvt\.? Ltd\.?|Limited|Ltd\.?))',
            r'Legal Name[:\s-]+([A-Za-z0-9\s&.,()\-]+?(?:Private Limited|Pvt\.? Ltd\.?|Limited|Ltd\.?))',
            r'Corporate Name[:\s-]+([A-Za-z0-9\s&.,()\-]+?(?:Private Limited|Pvt\.? Ltd\.?|Limited|Ltd\.?))',
            r'Registered Name[:\s-]+([A-Za-z0-9\s&.,()\-]+?(?:Private Limited|Pvt\.? Ltd\.?|Limited|Ltd\.?))',
            r'Name of Company[:\s-]+([A-Za-z0-9\s&.,()\-]+?(?:Private Limited|Pvt\.? Ltd\.?|Limited|Ltd\.?))',
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                legal_name = match.group(1).strip()
                if self._is_valid_legal_name(legal_name):
                    return legal_name
        
        # Fallback: look for company designations
        company_patterns = [
            r'([A-Za-z0-9\s&.,()\-]+?(?:Private Limited|Pvt\.? Ltd\.?))',
            r'([A-Za-z0-9\s&.,()\-]+?(?:Limited|Ltd\.?))',
            r'([A-Za-z0-9\s&.,()\-]+?(?:Incorporated|Inc\.?))',
        ]
        
        for pattern in company_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if self._is_valid_legal_name(match):
                    return match.strip()
        
        return None
    
    def _is_valid_legal_name(self, name):
        """Validate if name looks like a legal company name"""
        if not name or len(name) < 5 or len(name) > 200:
            return False
        
        # Should contain company designation
        if not re.search(r'(private limited|pvt\.?\s*ltd\.?|limited|ltd\.?|incorporated|inc\.?)', name, re.IGNORECASE):
            return False
        
        # Should have reasonable structure
        words = name.split()
        if len(words) < 2:
            return False
        
        # Should not be too generic
        generic_terms = ['company', 'corporation', 'enterprise', 'business']
        if all(term not in name.lower() for term in generic_terms):
            return True
        
        return False
    
    def extract_accurate_founders(self, text):
        """Extract accurate founder/director names"""
        founder_patterns = [
            r'Directors?[:\s-]+([A-Za-z\s.,]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
            r'Founders?[:\s-]+([A-Za-z\s.,]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
            r'Promoters?[:\s-]+([A-Za-z\s.,]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
            r'Managing Director[:\s-]+([A-Za-z\s.]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
            r'CEO[:\s-]+([A-Za-z\s.]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
            r'Key Management[:\s-]+([A-Za-z\s.,]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
            r'Board of Directors[:\s-]+([A-Za-z\s.,]+?(?=\s*(?:\.|,|$|[A-Z]|\d))',
        ]
        
        founders = []
        for pattern in founder_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                # Split multiple names
                names = re.split(r'[,\s]+and\s+|[,\n]', match)
                for name in names:
                    clean_name = name.strip()
                    if self._is_valid_person_name(clean_name):
                        founders.append(clean_name)
        
        return list(set(founders))
    
    def _is_valid_person_name(self, name):
        """Validate if string looks like a person name"""
        if len(name) < 3 or len(name) > 50:
            return False
        
        # Should contain only letters, spaces, and common name characters
        if not re.match(r'^[A-Za-z\s\.\-]+$', name):
            return False
        
        # Should have reasonable word count
        words = name.split()
        if len(words) < 1 or len(words) > 4:
            return False
        
        # Check if it looks like a person name (not a company name)
        if any(word.lower() in ['company', 'limited', 'pvt', 'ltd', 'corporation', 'private'] for word in words):
            return False
        
        # Should have title case for first letter of each word
        if not all(word[0].isupper() for word in words if word):
            return False
        
        return True
    
    def extract_incorporation_year(self, text):
        """Extract exact incorporation/founding year"""
        year_patterns = [
            r'Incorporated[:\s-]+(\d{4})',
            r'Incorporation Date[:\s-]+\d{2}[-/]\d{2}[-/](\d{4})',
            r'Date of Incorporation[:\s-]+\d{2}[-/]\d{2}[-/](\d{4})',
            r'Founded[:\s-]+(\d{4})',
            r'Established[:\s-]+(\d{4})',
            r'Registration Date[:\s-]+\d{2}[-/]\d{2}[-/](\d{4})',
            r'Year of Incorporation[:\s-]+(\d{4})',
            r'Since\s+(\d{4})',
            r'Started in\s+(\d{4})',
        ]
        
        for pattern in year_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    year = int(match.group(1))
                    if 1800 <= year <= 2024:
                        return year
                except ValueError:
                    continue
        return None
    
    def extract_industry_type(self, text):
        """Extract industry type with better patterns"""
        industry_patterns = [
            r'Industry[:\s-]+\s*([^\n\r.,;]+)',
            r'Sector[:\s-]+\s*([^\n\r.,;]+)',
            r'Business[:\s-]+\s*([^\n\r.,;]+)',
            r'Category[:\s-]+\s*([^\n\r.,;]+)',
            r'Industry Type[:\s-]+\s*([^\n\r.,;]+)',
            r'Core Business[:\s-]+\s*([^\n\r.,;]+)',
            r'Operates in[:\s-]+\s*([^\n\r.,;]+)',
        ]
        
        for pattern in industry_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                industry = match.group(1).strip()
                if len(industry) > 2 and len(industry) < 100:
                    return industry
        return None
    
    def extract_financial_info(self, text):
        """Extract financial information like revenue, turnover"""
        financial_patterns = [
            r'Revenue[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Turnover[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Annual Revenue[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Annual Turnover[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Sales[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Profit[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Net Profit[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
            r'Gross Profit[:\-]\s*([₹$€£]?\s*[\d,]+\.?\d*\s*(?:million|billion|cr|lakh|thousand|crore|CR|Lakh)?)',
        ]
        
        financial_data = {}
        for pattern in financial_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                key = re.search(r'^[A-Za-z\s]+', pattern).group().strip()
                value = match.group(1).strip()
                if value:
                    financial_data[key] = value
        
        return financial_data
    
    def extract_relevant_social_links(self, soup, base_url, company_name):
        """Extract only relevant social media links"""
        social_platforms = {
            'linkedin': ['linkedin.com/company/', 'linkedin.com/in/'],
            'twitter': ['twitter.com/', 'x.com/'],
            'facebook': ['facebook.com/', 'fb.com/'],
            'instagram': ['instagram.com/'],
            'youtube': ['youtube.com/c/', 'youtube.com/user/', 'youtube.com/channel/'],
        }
        
        social_links = {}
        all_links = soup.find_all('a', href=True)
        
        for link in all_links:
            href = link.get('href', '')
            link_text = link.get_text().lower()
            link_title = link.get('title', '').lower()
            
            for platform, domains in social_platforms.items():
                for domain in domains:
                    if domain in href.lower():
                        full_url = urljoin(base_url, href)
                        
                        # Verify it's likely the company's profile
                        if self._is_company_social_link(full_url, company_name, platform, link_text, link_title):
                            if platform not in social_links:
                                social_links[platform] = full_url
                        break
        
        return social_links
    
    def _is_company_social_link(self, url, company_name, platform, link_text, link_title):
        """Verify if social link belongs to the company"""
        company_words = [word.lower() for word in company_name.split() if len(word) > 2]
        url_lower = url.lower()
        text_combined = (link_text + ' ' + link_title).lower()
        
        # Check if company name appears in URL or link text
        name_match_url = sum(1 for word in company_words if word in url_lower)
        name_match_text = sum(1 for word in company_words if word in text_combined)
        
        # For LinkedIn, check for company pattern
        if platform == 'linkedin' and '/company/' in url_lower:
            return True
        
        # For other platforms, require at least one company word match
        if name_match_url >= 1 or name_match_text >= 1:
            return True
        
        # Check for social media indicators in link text
        social_indicators = ['follow us', 'connect with', 'find us on', 'social media']
        if any(indicator in text_combined for indicator in social_indicators):
            return True
            
        return False
    
    def _calculate_data_quality(self, data):
        """Calculate data quality score"""
        score = 0
        if data['cin_number']:
            score += 40
        if data['addresses']:
            score += 30
        if data['founders']:
            score += 15
        if data['legal_name']:
            score += 15
        return score
    
    def scrape_website_deep(self, url, company_name):
        """Enhanced scraping with deep data extraction"""
        try:
            print(f"Deep scraping: {url}")
            
            # Validate and clean URL
            parsed_url = urlparse(url)
            if not parsed_url.scheme:
                url = 'https://' + url
            
            response = self.session.get(url, timeout=20)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style", "nav", "header", "footer"]):
                script.decompose()
            
            text_content = soup.get_text()
            # Clean text content
            lines = (line.strip() for line in text_content.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = ' '.join(chunk for chunk in chunks if chunk)
            
            # Extract various data points with enhanced methods
            emails = self.extract_emails(clean_text)
            phones = self.extract_phones(clean_text)
            addresses = self.extract_exact_addresses(clean_text, company_name)
            cin_number = self.extract_legal_cin_number(clean_text)
            registration_number = self.extract_registration_number(clean_text)
            founders = self.extract_accurate_founders(clean_text)
            founded_year = self.extract_incorporation_year(clean_text)
            industry_type = self.extract_industry_type(clean_text)
            legal_name = self.extract_legal_company_name(clean_text, company_name)
            financial_info = self.extract_financial_info(clean_text)
            social_links = self.extract_relevant_social_links(soup, url, company_name)
            
            data_quality = self._calculate_data_quality({
                'cin_number': cin_number, 
                'addresses': addresses, 
                'founders': founders, 
                'legal_name': legal_name
            })
            
            return {
                'url': url,
                'legal_name': legal_name,
                'emails': emails,
                'phone_numbers': phones,
                'addresses': addresses,
                'cin_number': cin_number,
                'registration_number': registration_number,
                'founders': founders,
                'founded_year': founded_year,
                'industry_type': industry_type,
                'financial_info': financial_info,
                'social_media_links': social_links,
                'status': 'success',
                'title': soup.title.string if soup.title else None,
                'data_quality': data_quality
            }
            
        except Exception as e:
            print(f"Error deep scraping {url}: {e}")
            return {
                'url': url,
                'legal_name': None,
                'emails': [],
                'phone_numbers': [],
                'addresses': [],
                'cin_number': None,
                'registration_number': None,
                'founders': [],
                'founded_year': None,
                'industry_type': None,
                'financial_info': {},
                'social_media_links': {},
                'status': f'error: {str(e)}',
                'title': None,
                'data_quality': 0
            }
    
    def scrape_website(self, url):
        """Main method to scrape website data with enhanced extraction"""
        try:
            print(f"Scraping: {url}")
            
            # Validate and clean URL
            parsed_url = urlparse(url)
            if not parsed_url.scheme:
                url = 'https://' + url
            
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            text_content = soup.get_text()
            # Clean text content
            lines = (line.strip() for line in text_content.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = ' '.join(chunk for chunk in chunks if chunk)
            
            # Extract various data points
            emails = self.extract_emails(clean_text)
            phones = self.extract_phones(clean_text)
            addresses = self.extract_exact_addresses(clean_text, "")
            cin_number = self.extract_legal_cin_number(clean_text)
            registration_number = self.extract_registration_number(clean_text)
            founders = self.extract_accurate_founders(clean_text)
            founded_year = self.extract_incorporation_year(clean_text)
            industry_type = self.extract_industry_type(clean_text)
            financial_info = self.extract_financial_info(clean_text)
            social_links = self.extract_social_links(soup, url)
            
            return {
                'url': url,
                'emails': emails,
                'phone_numbers': phones,
                'addresses': addresses,
                'cin_number': cin_number,
                'registration_number': registration_number,
                'founders': founders,
                'founded_year': founded_year,
                'industry_type': industry_type,
                'financial_info': financial_info,
                'social_media_links': social_links,
                'status': 'success',
                'title': soup.title.string if soup.title else None
            }
            
        except Exception as e:
            print(f"Error scraping {url}: {e}")
            return {
                'url': url,
                'emails': [],
                'phone_numbers': [],
                'addresses': [],
                'cin_number': None,
                'registration_number': None,
                'founders': [],
                'founded_year': None,
                'industry_type': None,
                'financial_info': {},
                'social_media_links': {},
                'status': f'error: {str(e)}',
                'title': None
            }