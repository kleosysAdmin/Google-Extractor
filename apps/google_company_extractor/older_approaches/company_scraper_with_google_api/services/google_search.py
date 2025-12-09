# company_scraper/services/google_search.py
import requests
import json
from django.conf import settings
from urllib.parse import quote
import time

class GoogleSearchService:
    def __init__(self):
        self.api_key = settings.GOOGLE_API_KEY
        self.cx = settings.GOOGLE_CX
        self.base_url = settings.CSE_API_URL
    
    def search_company(self, company_name):
        """Deep company search focusing on official sources and legal documents"""
        try:
            # More targeted search queries for legal and official information
            search_queries = [
                f'"{company_name}" CIN number U',
                f'"{company_name}" Corporate Identity Number',
                f'"{company_name}" Ministry of Corporate Affairs',
                f'"{company_name}" MCA registration',
                f'"{company_name}" company master data',
                f'"{company_name}" registered office address',
                f'"{company_name}" corporate office',
                f'"{company_name}" legal name',
                f'"{company_name}" Wikipedia',
                f'"{company_name}" official website',
                f'"{company_name}" contact details',
                f'"{company_name}" directors founders',
                f'"{company_name}" incorporation date',
                f'"{company_name}" company profile',
            ]
            
            all_results = []
            seen_domains = set()
            
            for query in search_queries:
                try:
                    params = {
                        'key': self.api_key,
                        'cx': self.cx,
                        'q': query,
                        'num': 10,  # More results for comprehensive search
                        'gl': 'in',
                        'lr': 'lang_en'
                    }
                    
                    response = requests.get(self.base_url, params=params, timeout=15)
                    response.raise_for_status()
                    
                    data = response.json()
                    
                    if 'items' in data:
                        for item in data['items']:
                            domain = self.get_domain_from_url(item.get('link', ''))
                            
                            # Enhanced quality filtering
                            if (self._is_high_quality_result(item, company_name) and 
                                domain not in seen_domains):
                                
                                seen_domains.add(domain)
                                result = {
                                    'title': item.get('title', ''),
                                    'link': item.get('link', ''),
                                    'snippet': item.get('snippet', ''),
                                    'query': query,
                                    'displayLink': item.get('displayLink', ''),
                                    'domain': domain,
                                    'relevance_score': self._calculate_relevance_score(item, company_name, query),
                                    'is_official_source': self._is_official_source(domain, item['title'])
                                }
                                all_results.append(result)
                    
                    time.sleep(1)  # Respect API limits
                    
                except Exception as e:
                    print(f"Error in search query '{query}': {e}")
                    continue
            
            # Sort by relevance and official source priority
            all_results.sort(key=lambda x: (x['is_official_source'], x['relevance_score']), reverse=True)
            return all_results[:25]  # Return comprehensive results
            
        except Exception as e:
            print(f"Google search error: {e}")
            return []
    
    def get_domain_from_url(self, url):
        """Extract domain from URL"""
        from urllib.parse import urlparse
        domain = urlparse(url).netloc.lower()
        return domain.replace('www.', '')
    
    def _is_high_quality_result(self, result, company_name):
        """Strict quality filtering for official and relevant sources"""
        title = result['title'].lower()
        snippet = result['snippet'].lower()
        link = result['link'].lower()
        company_lower = company_name.lower()
        
        # Priority domains for company information
        priority_domains = [
            'mca.gov.in', 'zaubacorp.com', 'tofler.in', 'companydetails.in',
            'corporateoffice.in', 'wikimedia.org', 'linkedin.com/company'
        ]
        
        # Exclude low-quality domains
        exclude_domains = [
            'facebook.com', 'twitter.com', 'instagram.com', 'youtube.com',
            'pinterest.com', 'tiktok.com', 'justdial.com', 'indiamart.com',
            'tradeindia.com', 'quora.com', 'reddit.com'
        ]
        
        domain = self.get_domain_from_url(link)
        
        # Always include priority domains
        if any(priority in domain for priority in priority_domains):
            return True
        
        # Exclude spammy domains
        if any(excluded in domain for excluded in exclude_domains):
            return False
        
        # Check for company name relevance with strict matching
        company_words = [word for word in company_lower.split() if len(word) > 2]
        title_match_score = sum(1 for word in company_words if word in title)
        snippet_match_score = sum(1 for word in company_words if word in snippet)
        
        # Require strong matches
        return title_match_score >= 2 or snippet_match_score >= 2
    
    def _is_official_source(self, domain, title):
        """Check if source is official or authoritative"""
        official_domains = [
            'mca.gov.in', 'zaubacorp.com', 'tofler.in', 'wikipedia.org',
            'linkedin.com', 'crunchbase.com', 'bloomberg.com'
        ]
        
        official_indicators = [
            'ministry of corporate affairs', 'mca', 'cin', 'registration',
            'incorporated', 'private limited', 'pvt ltd', 'company master data'
        ]
        
        if any(official in domain for official in official_domains):
            return True
        
        title_lower = title.lower()
        if any(indicator in title_lower for indicator in official_indicators):
            return True
        
        return False
    
    def _calculate_relevance_score(self, result, company_name, query):
        """Calculate detailed relevance score"""
        score = 0
        title = result['title'].lower()
        snippet = result['snippet'].lower()
        link = result['link'].lower()
        company_lower = company_name.lower()
        
        # Company name matching
        company_words = company_lower.split()
        for word in company_words:
            if len(word) > 3:
                if word in title:
                    score += 10
                if word in snippet:
                    score += 5
        
        # Query-specific boosts
        if 'cin' in query.lower() or 'registration' in query.lower():
            score += 20
        
        if 'mca' in query.lower() or 'ministry' in query.lower():
            score += 15
        
        # Content quality indicators
        quality_indicators = [
            'corporate', 'company', 'registration', 'incorporated',
            'private limited', 'pvt ltd', 'cin', 'registration number'
        ]
        
        for indicator in quality_indicators:
            if indicator in title or indicator in snippet:
                score += 5
        
        # Domain authority
        domain = self.get_domain_from_url(link)
        if any(auth in domain for auth in ['mca.gov.in', 'wikipedia.org', 'zaubacorp.com']):
            score += 25
        
        return score