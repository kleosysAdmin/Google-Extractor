import json
import os
from urllib.parse import urlparse

class AdvancedURLFilter:
    """
    An advanced, multi-layered filter to identify and exclude URLs that are likely
    to be aggregators, directories, or listicles rather than genuine company websites.
    """
    def __init__(self, patterns_path=None):
        if patterns_path is None:
            # Construct path relative to this file's location
            dir_path = os.path.dirname(os.path.realpath(__file__))
            patterns_path = os.path.join(dir_path, 'exclusion_patterns.json')
            
        self.patterns = self._load_patterns(patterns_path)

    def _load_patterns(self, path):
        """Loads exclusion patterns from the specified JSON file."""
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Warning: Exclusion patterns file not found at {path}")
            return {}
        except json.JSONDecodeError:
            print(f"Warning: Could not decode JSON from {path}")
            return {}

    def is_excluded(self, url, title, description, search_query):
        """
        Runs a URL through all layers of the filter.
        Returns True if the URL should be excluded, False otherwise.
        """
        # Layer 1: Blocklist Checks (Fastest)
        if self._is_domain_excluded(url):
            print(f"[Filter] Excluded by domain: {url}")
            return True
        if self._has_excluded_keywords(title, 'excluded_keywords_in_title'):
            print(f"[Filter] Excluded by title keyword: {title}")
            return True
        if self._has_excluded_keywords(description, 'excluded_keywords_in_description'):
            print(f"[Filter] Excluded by description keyword: {description}")
            return True

        # Layer 2: URL Heuristic Analysis
        if self._is_url_path_suspicious(url):
            print(f"[Filter] Excluded by suspicious URL path: {url}")
            return True
        if self._is_query_in_url(url, search_query):
            print(f"[Filter] Excluded by query similarity in URL: {url}")
            return True
            
        return False

    def _is_domain_excluded(self, url):
        """Checks if the URL's domain is on the blocklist."""
        try:
            domain = urlparse(url).netloc
            excluded_domains = self.patterns.get('excluded_domains', [])
            return any(ex_domain in domain for ex_domain in excluded_domains)
        except:
            return False

    def _has_excluded_keywords(self, text, pattern_key):
        """Checks if text (title/desc) contains any blocked keywords."""
        if not text:
            return False
        excluded_keywords = self.patterns.get(pattern_key, [])
        return any(keyword in text.lower() for keyword in excluded_keywords)

    def _is_url_path_suspicious(self, url):
        """Analyzes the URL's structure for suspicious patterns."""
        thresholds = self.patterns.get('heuristic_thresholds', {})
        try:
            parsed_url = urlparse(url)
            path = parsed_url.path
            
            # Check for excluded path segments (e.g., /blog/, /article/)
            excluded_segments = self.patterns.get('excluded_path_segments', [])
            if any(segment in path for segment in excluded_segments):
                return True

            # Check path depth
            max_depth = thresholds.get('max_url_path_depth', 5)
            if path.count('/') > max_depth:
                return True
                
            # Check subdomain count
            hostname = parsed_url.hostname or ""
            max_subdomains = thresholds.get('max_subdomain_count', 3)
            if hostname.count('.') > max_subdomains: # e.g., sub1.sub2.domain.com has 3 dots
                return True

        except:
            return False
        return False

    def _is_query_in_url(self, url, search_query):
        """Checks if a high percentage of the search query is in the URL path."""
        thresholds = self.patterns.get('heuristic_thresholds', {})
        threshold = thresholds.get('query_similarity_threshold', 0.6)
        try:
            path = urlparse(url).path.lower()
            query_words = set(search_query.lower().split())
            if not query_words:
                return False

            words_in_path = sum(1 for word in query_words if word in path)
            similarity = words_in_path / len(query_words)
            
            return similarity >= threshold
        except:
            return False

# Create a single instance to be used across the app
url_filter = AdvancedURLFilter()