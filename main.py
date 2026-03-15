#!/usr/bin/env python3
"""
FOA Ingestion and Semantic Tagging - Screening Task
Ingests FOA URLs from Grants.gov or NSF, extracts structured fields, 
applies rule-based semantic tags, and outputs JSON and CSV formats.
"""

import argparse
import json
import csv
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urlparse
from io import BytesIO

import requests
from bs4 import BeautifulSoup
import pdfplumber


class FOAExtractor:
    """Extract structured data from Funding Opportunity Announcements (Grants.gov and NSF)."""
    
    # Controlled ontology for semantic tagging
    RESEARCH_DOMAINS = [
        "artificial intelligence", "machine learning", "data science",
        "biomedical", "health sciences", "clinical research",
        "environmental", "climate", "sustainability",
        "education", "stem education", "workforce development",
        "social sciences", "behavioral sciences", "psychology",
        "engineering", "computer science", "information technology",
        "physics", "chemistry", "materials science",
        "neuroscience", "biology", "genomics",
        "public health", "epidemiology", "global health",
        "cybersecurity", "privacy", "information security"
    ]
    
    METHODS_APPROACHES = [
        "computational modeling", "simulation", "data analytics",
        "randomized controlled trial", "clinical trial", "experimental",
        "survey", "observational study", "longitudinal study",
        "qualitative research", "mixed methods", "case study",
        "community-based participatory research", "intervention",
        "machine learning", "natural language processing", "deep learning",
        "implementation science", "translational research",
        "systems approach", "interdisciplinary", "collaborative research"
    ]
    
    POPULATIONS = [
        "students", "k-12", "undergraduate", "graduate",
        "children", "adolescents", "young adults", "elderly",
        "women", "minority", "underrepresented", "rural",
        "urban", "veterans", "indigenous", "disabled",
        "low-income", "healthcare workers", "educators",
        "researchers", "early career", "postdoctoral"
    ]
    
    SPONSOR_THEMES = [
        "innovation", "workforce", "capacity building",
        "infrastructure", "collaboration", "partnership",
        "diversity", "equity", "inclusion",
        "training", "education", "mentoring",
        "technology transfer", "commercialization",
        "open science", "reproducibility", "transparency",
        "national security", "economic development",
        "health disparities", "access to care"
    ]
    
    def __init__(self, url: str):
        self.url = url
        self.domain = urlparse(url).netloc
        
    def fetch_content(self) -> str:
        """Fetch content from URL (HTML or PDF)."""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(self.url, headers=headers, timeout=30)
        response.raise_for_status()
        
        content_type = response.headers.get('Content-Type', '')
        
        if 'application/pdf' in content_type:
            return self._extract_pdf_text(response.content)
        else:
            return response.text
    
    def _extract_pdf_text(self, pdf_content: bytes) -> str:
        """Extract text from PDF bytes."""
        text_parts = []
        with pdfplumber.open(BytesIO(pdf_content)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        return '\n'.join(text_parts)
    
    def normalize_text(self, text: str) -> str:
        """Normalize raw text for downstream processing."""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters that interfere with parsing
        text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]', '', text)
        return text.strip()
    
    def parse_html(self, html_content: str) -> Dict:
        """Parse HTML content and extract FOA fields."""
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Remove script and style elements first
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # Extract text for processing
        full_text = soup.get_text(separator=' ', strip=True)
        full_text = self.normalize_text(full_text)
        
        # Try to find main content area (Grants.gov specific)
        main_content = soup.find('main') or soup.find('div', class_='main-content') or soup.find('article')
        if main_content:
            content_text = main_content.get_text(separator=' ', strip=True)
            content_text = self.normalize_text(content_text)
        else:
            content_text = full_text
        
        # Use content_text for extraction (cleaner), full_text as fallback
        primary_text = content_text if len(content_text) > 200 else full_text
        
        # Extract structured fields
        foa_data = {
            'foa_id': self._extract_foa_id(soup, primary_text),
            'title': self._extract_title(soup, primary_text),
            'agency': self._extract_agency(soup, primary_text),
            'open_date': self._extract_open_date(soup, primary_text),
            'close_date': self._extract_close_date(soup, primary_text),
            'eligibility': self._extract_eligibility(soup, primary_text),
            'description': self._extract_description(soup, primary_text),
            'award_range': self._extract_award_range(soup, primary_text),
            'source_url': self.url,
            'ingestion_date': datetime.now().isoformat()
        }
        
        # Apply semantic tags using the cleaner text
        foa_data['semantic_tags'] = self._apply_semantic_tags(primary_text)
        
        return foa_data
    
    def _extract_foa_id(self, soup: BeautifulSoup, text: str) -> str:
        """Extract or generate FOA ID."""
        # Try to find common ID patterns
        patterns = [
            r'(?:FOA|RFA|PA|PAR|NOT|RFP)[-\s]?[A-Z]{2,4}[-\s]?\d{2,4}[-\s]?\d{3,6}',
            r'(?:Opportunity|Funding|Grant)\s+(?:Number|ID):\s*([A-Z0-9-]+)',
            r'CFDA\s+Number:\s*(\d+\.\d+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0).strip()
        
        # Generate ID from URL if not found
        from hashlib import md5
        return f"FOA-{md5(self.url.encode()).hexdigest()[:8].upper()}"
    
    def _extract_title(self, soup: BeautifulSoup, text: str) -> str:
        """Extract FOA title."""
        # Try Grants.gov specific selectors first
        for selector in [
            'h1.opportunity-title',
            'h1[class*="title"]',
            '.opportunity-header h1',
            'h1',
            'title'
        ]:
            element = soup.select_one(selector)
            if element:
                title = element.get_text(strip=True)
                if 20 < len(title) < 500 and not title.startswith(('http', 'www', 'Grant')):
                    return self.normalize_text(title)
        
        # Try meta tags
        for meta in ['og:title', 'twitter:title']:
            element = soup.find('meta', property=meta) or soup.find('meta', attrs={'name': meta})
            if element and element.get('content'):
                title = element.get('content')
                if 20 < len(title) < 500:
                    return self.normalize_text(title)
        
        # Look for title-like patterns in text
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        for line in lines[:30]:
            # Skip navigation, common headers, short lines
            if any(skip in line.lower() for skip in ['menu', 'search', 'login', 'register', 'skip to', 'official website']):
                continue
            if 30 < len(line) < 300 and not line.startswith(('http', 'www')):
                return self.normalize_text(line)[:500]
        
        return "Title not found"
    
    def _extract_agency(self, soup: BeautifulSoup, text: str) -> str:
        """Extract funding agency from FOA."""
        # Common federal agencies
        agencies = [
            'National Science Foundation', 'NSF',
            'National Institutes of Health', 'NIH',
            'Department of Energy', 'DOE',
            'Department of Defense', 'DOD', 'DARPA',
            'Department of Education', 'ED',
            'Department of Health and Human Services', 'HHS',
            'NASA', 'USDA', 'NOAA', 'EPA', 'NEH', 'NEA'
        ]
        
        for agency in agencies:
            if re.search(rf'\b{re.escape(agency)}\b', text, re.IGNORECASE):
                return agency
        
        # Check domain for source-specific defaults
        if 'nsf.gov' in self.domain:
            return 'National Science Foundation (NSF)'
        elif 'nih.gov' in self.domain:
            return 'National Institutes of Health (NIH)'
        elif 'grants.gov' in self.domain:
            return 'Multiple Federal Agencies (Grants.gov)'
        
        return "See announcement for agency details"
    
    def _extract_dates(self, text: str) -> List[str]:
        """Extract dates in various formats."""
        date_patterns = [
            r'\d{4}-\d{2}-\d{2}',  # ISO format
            r'\d{1,2}/\d{1,2}/\d{4}',  # MM/DD/YYYY
            r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}',
            r'\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}'
        ]
        
        dates = []
        for pattern in date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            dates.extend(matches)
        
        return dates
    
    def _extract_open_date(self, soup: BeautifulSoup, text: str) -> Optional[str]:
        """Extract opening date."""
        # Look for open/release/posted dates
        open_patterns = [
            r'(?:Open|Release|Posted|Published)\s+Date:\s*([^\n]+)',
            r'(?:Opening|Available)\s+(?:on|from):\s*([^\n]+)'
        ]
        
        for pattern in open_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1).strip()
                return self._normalize_date(date_str)
        
        return None
    
    def _extract_close_date(self, soup: BeautifulSoup, text: str) -> Optional[str]:
        """Extract closing/deadline date."""
        close_patterns = [
            r'(?:Close|Closing|Deadline|Due)\s+Date:\s*([^\n]+)',
            r'(?:Applications|Proposals)\s+(?:due|must be submitted)\s+(?:by|before):\s*([^\n]+)',
            r'Submission\s+Deadline:\s*([^\n]+)'
        ]
        
        for pattern in close_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1).strip()
                return self._normalize_date(date_str)
        
        return None
    
    def _normalize_date(self, date_str: str) -> str:
        """Normalize date to ISO format."""
        # Try to parse common formats
        formats = [
            '%Y-%m-%d',
            '%m/%d/%Y',
            '%B %d, %Y',
            '%b %d, %Y',
            '%d %B %Y',
            '%d %b %Y'
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(date_str[:20], fmt)
                return dt.strftime('%Y-%m-%d')
            except ValueError:
                continue
        
        return date_str  # Return as-is if parsing fails
    
    def _extract_eligibility(self, soup: BeautifulSoup, text: str) -> str:
        """Extract eligibility information."""
        eligibility_patterns = [
            r'(?:Eligibility|Eligible\s+Applicants?):\s*([^\n]{50,500})',
            r'Who\s+(?:can|may)\s+apply:\s*([^\n]{50,500})'
        ]
        
        for pattern in eligibility_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return self.normalize_text(match.group(1))[:1000]
        
        # Look for common eligibility keywords
        if re.search(r'\b(?:universities?|colleges?|institutions?)\b', text, re.IGNORECASE):
            start = text.lower().find('eligible')
            if start != -1:
                snippet = text[start:start+500]
                return self.normalize_text(snippet)[:1000]
        
        return "See full announcement for eligibility details"
    
    def _extract_description(self, soup: BeautifulSoup, text: str) -> str:
        """Extract program description."""
        # Look for description sections
        desc_patterns = [
            r'(?:Program\s+)?Description:\s*([^\n]{100,2000})',
            r'(?:Overview|Summary):\s*([^\n]{100,2000})',
            r'Purpose:\s*([^\n]{100,2000})'
        ]
        
        for pattern in desc_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return self.normalize_text(match.group(1))[:2000]
        
        # Fallback: extract first substantial paragraph
        paragraphs = text.split('\n')
        for para in paragraphs:
            if 100 < len(para) < 2000:
                return self.normalize_text(para)[:2000]
        
        return "See full announcement for program description"
    
    def _extract_award_range(self, soup: BeautifulSoup, text: str) -> Optional[str]:
        """Extract award amount range."""
        award_patterns = [
            r'Award\s+(?:Amount|Range|Size):\s*\$?([\d,]+(?:\s*-\s*\$?[\d,]+)?)',
            r'Funding:\s*\$?([\d,]+(?:\s*-\s*\$?[\d,]+)?)',
            r'\$\s*([\d,]+)\s*(?:to|-)\s*\$?\s*([\d,]+)'
        ]
        
        for pattern in award_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0).strip()
        
        return None
    
    def _apply_semantic_tags(self, text: str) -> Dict[str, List[str]]:
        """Apply rule-based semantic tags using controlled ontology."""
        text_lower = text.lower()
        
        tags = {
            'research_domains': [],
            'methods_approaches': [],
            'populations': [],
            'sponsor_themes': []
        }
        
        # Tag research domains
        for domain in self.RESEARCH_DOMAINS:
            if domain in text_lower:
                tags['research_domains'].append(domain)
        
        # Tag methods/approaches
        for method in self.METHODS_APPROACHES:
            if method in text_lower:
                tags['methods_approaches'].append(method)
        
        # Tag populations
        for population in self.POPULATIONS:
            if population in text_lower:
                tags['populations'].append(population)
        
        # Tag sponsor themes
        for theme in self.SPONSOR_THEMES:
            if theme in text_lower:
                tags['sponsor_themes'].append(theme)
        
        return tags


def export_json(data: Dict, output_path: Path):
    """Export FOA data to JSON."""
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✓ Exported JSON to {output_path}")


def export_csv(data: Dict, output_path: Path):
    """Export FOA data to CSV."""
    # Flatten the data for CSV
    flat_data = {
        'foa_id': data['foa_id'],
        'title': data['title'],
        'agency': data['agency'],
        'open_date': data['open_date'],
        'close_date': data['close_date'],
        'eligibility': data['eligibility'],
        'description': data['description'],
        'award_range': data['award_range'],
        'source_url': data['source_url'],
        'ingestion_date': data['ingestion_date'],
        'research_domains': '; '.join(data['semantic_tags']['research_domains']),
        'methods_approaches': '; '.join(data['semantic_tags']['methods_approaches']),
        'populations': '; '.join(data['semantic_tags']['populations']),
        'sponsor_themes': '; '.join(data['semantic_tags']['sponsor_themes'])
    }
    
    with open(output_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=flat_data.keys())
        writer.writeheader()
        writer.writerow(flat_data)
    print(f"✓ Exported CSV to {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='FOA Ingestion and Semantic Tagging Tool (Grants.gov and NSF)'
    )
    parser.add_argument(
        '--url',
        required=True,
        help='URL of the FOA to ingest (Grants.gov or NSF)'
    )
    parser.add_argument(
        '--out_dir',
        default='./out',
        help='Output directory for JSON and CSV files (default: ./out)'
    )
    
    args = parser.parse_args()
    
    # Create output directory
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Starting FOA ingestion from: {args.url}")
    
    try:
        # Initialize extractor
        extractor = FOAExtractor(args.url)
        
        # Fetch content
        print("Fetching content...")
        content = extractor.fetch_content()
        
        # Parse and extract
        print("Extracting structured fields...")
        foa_data = extractor.parse_html(content)
        
        # Display summary
        print("FOA EXTRACTION SUMMARY")
        print(f"FOA ID: {foa_data['foa_id']}")
        print(f"Title: {foa_data['title'][:80]}...")
        print(f"Agency: {foa_data['agency']}")
        print(f"Open Date: {foa_data['open_date']}")
        print(f"Close Date: {foa_data['close_date']}")
        print(f"\nSemantic Tags Applied:")
        for category, tags in foa_data['semantic_tags'].items():
            if tags:
                print(f"  {category}: {len(tags)} tags")
        
        # Export outputs
        json_path = output_dir / 'foa.json'
        csv_path = output_dir / 'foa.csv'
        
        export_json(foa_data, json_path)
        export_csv(foa_data, csv_path)
        
        print("\n✓ FOA ingestion complete!")
        
    except Exception as e:
        print(f"\n✗ Error during FOA ingestion: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())