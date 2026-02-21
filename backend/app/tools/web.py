"""Web scraping and multi-source search tools for Jarvis AI Assistant."""

import re
import asyncio
import html2text
import requests
from urllib.parse import quote_plus, urlparse, parse_qs
from bs4 import BeautifulSoup
from langchain_core.tools import tool
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional
from dataclasses import dataclass, field
from config import get_logger

logger = get_logger("web_tools")


@dataclass
class SearchResult:
    """Represents a single search result."""
    title: str
    url: str
    snippet: str
    source: str  # Which search engine found this
    score: float = 1.0  # Higher = more credible (appears in multiple sources)
    
    def __hash__(self):
        # Normalize URL for comparison
        return hash(self._normalize_url())
    
    def __eq__(self, other):
        return self._normalize_url() == other._normalize_url()
    
    def _normalize_url(self) -> str:
        """Normalize URL for deduplication."""
        parsed = urlparse(self.url.lower().rstrip('/'))
        # Remove www. and trailing slashes
        domain = parsed.netloc.replace('www.', '')
        path = parsed.path.rstrip('/')
        return f"{domain}{path}"


class MultiSourceSearch:
    """Search across multiple sources in parallel and aggregate results."""
    
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
    }
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.executor = ThreadPoolExecutor(max_workers=5)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """
        Search multiple sources in parallel and return aggregated, deduplicated results.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            
        Returns:
            List of SearchResult objects, sorted by credibility score
        """
        # Define search functions to run in parallel
        search_tasks = [
            ('DuckDuckGo', self._search_duckduckgo),
            ('Bing', self._search_bing),
            ('Wikipedia', self._search_wikipedia),
            ('Google', self._search_google),
        ]
        
        all_results: List[SearchResult] = []
        successful_sources = []
        
        # Execute searches in parallel using ThreadPoolExecutor
        futures = {
            self.executor.submit(func, query): name 
            for name, func in search_tasks
        }
        
        for future in as_completed(futures, timeout=self.timeout + 5):
            source_name = futures[future]
            try:
                results = future.result(timeout=self.timeout)
                if results:
                    all_results.extend(results)
                    successful_sources.append(source_name)
                    logger.info(f"[{source_name}] Found {len(results)} results")
            except Exception as e:
                logger.warning(f"[{source_name}] Search failed: {str(e)[:100]}")
        
        if not all_results:
            logger.warning("All search sources failed or returned no results")
            return []
        
        # Aggregate and score results
        aggregated = self._aggregate_results(all_results)
        
        # Sort by score (higher = appeared in more sources)
        aggregated.sort(key=lambda r: (-r.score, -len(r.snippet)))
        
        logger.info(f"Aggregated {len(aggregated)} unique results from {successful_sources}")
        
        return aggregated[:max_results]
    
    def _aggregate_results(self, results: List[SearchResult]) -> List[SearchResult]:
        """
        Deduplicate and score results based on cross-source appearance.
        Results appearing in multiple sources get higher scores.
        """
        # Group by normalized URL
        url_groups: Dict[str, List[SearchResult]] = {}
        
        for result in results:
            key = result._normalize_url()
            if key not in url_groups:
                url_groups[key] = []
            url_groups[key].append(result)
        
        # Merge duplicates and calculate scores
        aggregated = []
        for url_key, group in url_groups.items():
            # Use the result with the longest snippet
            best = max(group, key=lambda r: len(r.snippet))
            
            # Score based on how many sources found this URL
            sources = list(set(r.source for r in group))
            best.score = len(sources)
            best.source = " + ".join(sources) if len(sources) > 1 else sources[0]
            
            aggregated.append(best)
        
        return aggregated
    
    def _search_duckduckgo(self, query: str) -> List[SearchResult]:
        """Search DuckDuckGo HTML endpoint."""
        try:
            url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
            response = requests.get(url, headers=self.HEADERS, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            results = []
            
            for item in soup.select('.result')[:5]:
                title_elem = item.select_one('.result__title')
                snippet_elem = item.select_one('.result__snippet')
                link_elem = item.select_one('.result__a')
                
                if not (title_elem and snippet_elem):
                    continue
                
                title = title_elem.get_text(strip=True)
                snippet = snippet_elem.get_text(strip=True)
                
                # Extract actual URL from DuckDuckGo redirect
                result_url = ""
                if link_elem and link_elem.get('href'):
                    href = link_elem.get('href')
                    if 'uddg=' in href:
                        parsed = parse_qs(urlparse(href).query)
                        result_url = parsed.get('uddg', [''])[0]
                    else:
                        result_url = href
                
                if result_url and title:
                    results.append(SearchResult(
                        title=title,
                        url=result_url,
                        snippet=snippet,
                        source='DuckDuckGo'
                    ))
            
            return results
        except Exception as e:
            logger.debug(f"DuckDuckGo search error: {e}")
            return []
    
    def _search_bing(self, query: str) -> List[SearchResult]:
        """Search Bing."""
        try:
            url = f"https://www.bing.com/search?q={quote_plus(query)}"
            response = requests.get(url, headers=self.HEADERS, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            results = []
            
            # Bing search results
            for item in soup.select('.b_algo')[:5]:
                title_elem = item.select_one('h2 a')
                snippet_elem = item.select_one('.b_caption p')
                
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                result_url = title_elem.get('href', '')
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""
                
                if result_url and title:
                    results.append(SearchResult(
                        title=title,
                        url=result_url,
                        snippet=snippet,
                        source='Bing'
                    ))
            
            return results
        except Exception as e:
            logger.debug(f"Bing search error: {e}")
            return []
    
    def _search_google(self, query: str) -> List[SearchResult]:
        """Search Google (scraping - may be rate limited)."""
        try:
            url = f"https://www.google.com/search?q={quote_plus(query)}&hl=en"
            headers = {**self.HEADERS, 'Accept-Language': 'en-US,en;q=0.9'}
            response = requests.get(url, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            results = []
            
            # Google search results - various selectors as Google changes often
            for item in soup.select('div.g')[:5]:
                title_elem = item.select_one('h3')
                link_elem = item.select_one('a')
                snippet_elem = item.select_one('div.VwiC3b') or item.select_one('span.aCOpRe')
                
                if not (title_elem and link_elem):
                    continue
                
                title = title_elem.get_text(strip=True)
                result_url = link_elem.get('href', '')
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""
                
                # Filter out Google's internal links
                if result_url.startswith('/search') or result_url.startswith('/url'):
                    if '/url?q=' in result_url:
                        result_url = parse_qs(urlparse(result_url).query).get('q', [''])[0]
                    else:
                        continue
                
                if result_url.startswith('http') and title:
                    results.append(SearchResult(
                        title=title,
                        url=result_url,
                        snippet=snippet,
                        source='Google'
                    ))
            
            return results
        except Exception as e:
            logger.debug(f"Google search error: {e}")
            return []
    
    def _search_wikipedia(self, query: str) -> List[SearchResult]:
        """Search Wikipedia API for authoritative content."""
        try:
            # Use Wikipedia's API for reliable results
            api_url = "https://en.wikipedia.org/w/api.php"
            params = {
                'action': 'query',
                'list': 'search',
                'srsearch': query,
                'srlimit': 3,
                'format': 'json',
                'srprop': 'snippet|titlesnippet'
            }
            
            response = requests.get(api_url, params=params, headers=self.HEADERS, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            results = []
            for item in data.get('query', {}).get('search', []):
                title = item.get('title', '')
                # Clean HTML from snippet
                snippet = BeautifulSoup(item.get('snippet', ''), 'html.parser').get_text()
                wiki_url = f"https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}"
                
                results.append(SearchResult(
                    title=title,
                    url=wiki_url,
                    snippet=snippet,
                    source='Wikipedia'
                ))
            
            return results
        except Exception as e:
            logger.debug(f"Wikipedia search error: {e}")
            return []


# Global instance
multi_search = MultiSourceSearch()


def clean_text(text: str) -> str:
    """Clean extracted text by removing extra whitespace."""
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)
    return text.strip()


@tool
def scrape_webpage(url: str) -> str:
    """Scrape and extract readable content from a webpage URL."""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        }
        
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form']):
            element.decompose()
        
        h = html2text.HTML2Text()
        h.ignore_links = False
        h.ignore_images = True
        h.body_width = 0
        
        text = clean_text(h.handle(str(soup)))
        
        if len(text) > 4000:
            text = text[:4000] + "\n\n[Truncated...]"
        
        return f"Content from {url}:\n\n{text}"
        
    except Exception as e:
        return f"Error scraping webpage: {str(e)}"


@tool
def search_web(query: str) -> str:
    """
    Search the web using multiple sources (DuckDuckGo, Bing, Google, Wikipedia) in parallel.
    Returns aggregated, deduplicated results with source attribution.
    Results appearing in multiple sources are ranked higher for credibility.
    """
    try:
        results = multi_search.search(query, max_results=8)
        
        if not results:
            return f"No results found for '{query}' across all search sources."
        
        # Format results for the LLM
        output_parts = [f"Search Results for '{query}':\n"]
        output_parts.append(f"(Searched: DuckDuckGo, Bing, Google, Wikipedia)\n")
        
        for i, result in enumerate(results, 1):
            credibility = ""
            if result.score > 1:
                credibility = f" [✓ Verified by {int(result.score)} sources]"
            
            output_parts.append(f"""
--- Result {i}{credibility} ---
Title: {result.title}
Source Engine: {result.source}
URL: {result.url}
Summary: {result.snippet}
""")
        
        return "\n".join(output_parts)
            
    except Exception as e:
        logger.error(f"Multi-source search error: {e}")
        return f"Error searching web: {str(e)}"
