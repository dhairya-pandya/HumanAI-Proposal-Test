# FOA Scraper for NSF (and Grants.gov)
 
A Python tool that grabs funding announcements from NSF and Grants.gov, pulls out the important bits, and tags them so they're easier to search through later.
 
**Note:** Works reliably with NSF pages. Grants.gov support is experimental - many pages use JavaScript rendering and won't scrape properly. Not compulsory for the screening task, it works fine with one source - NSF, and the other can be fixed later.

## What This Does

Research offices spend way too much time manually parsing funding announcements. This tool automates the boring parts:
- Fetches FOA content from Grants.gov or NSF URLs (handles both HTML and PDF)
- Pulls out structured data like deadlines, eligibility, and award amounts
- Tags each FOA with relevant keywords from a controlled list
- Spits out clean JSON and CSV files you can actually use

## How It Works
Here is the Architecture showcasing the working of the script.

```mermaid
flowchart TD
    A[Input URL<br/>Grants.gov or NSF] --> B[Fetch Content<br/>HTML or PDF]
    B --> C[Normalize Text<br/>Clean & standardize]
    C --> D[Parse & Extract Fields<br/>ID, title, dates, eligibility, etc.]
    D --> E[Apply Semantic Tags<br/>Rule-based matching]
    E --> F[Research Domains<br/>31 tags]
    E --> G[Methods & Approaches<br/>18 tags]
    E --> H[Populations<br/>18 tags]
    E --> I[Sponsor Themes<br/>18 tags]
    F --> J[Generate Outputs<br/>JSON + CSV]
    G --> J
    H --> J
    I --> J
    
    style A fill:#E6F1FB,stroke:#185FA5
    style B fill:#EEEDFE,stroke:#534AB7
    style C fill:#EEEDFE,stroke:#534AB7
    style D fill:#E1F5EE,stroke:#0F6E56
    style E fill:#FAEEDA,stroke:#854F0B
    style F fill:#EAF3DE,stroke:#3B6D11
    style G fill:#EAF3DE,stroke:#3B6D11
    style H fill:#EAF3DE,stroke:#3B6D11
    style I fill:#EAF3DE,stroke:#3B6D11
    style J fill:#FAECE7,stroke:#993C1D
```

### Ingestion
Point it at a Grants.gov or NSF URL. The tool fetches the page, handles both HTML and PDF formats, and cleans up the text for processing.

### Field Extraction
It looks for and extracts:
- **FOA ID** - Pulled from the doc, or generated if missing
- **Title** - The main heading
- **Agency** - Which federal agency is funding this (NSF, NIH, DOE, etc.)
- **Dates** - Open and close dates in ISO format (YYYY-MM-DD)
- **Eligibility** - Who can apply
- **Description** - What the program funds
- **Award Range** - Dollar amounts, when available
- **Source URL** - The original link
- **Ingestion Date** - When you ran the script

### Semantic Tagging

This is the useful part. The tool scans the FOA text and tags it across four categories:

**Research Domains** (31 options) - Subject areas like AI/ML, biomedical research, climate science, education, etc.

**Methods** (18 options) - Research approaches like clinical trials, computational modeling, surveys, machine learning, etc.

**Populations** (18 options) - Target groups like students, veterans, rural communities, etc.

**Themes** (18 options) - Sponsor priorities like innovation, diversity, workforce development, etc.

The tagging uses exact string matching. If "machine learning" appears in the text, it gets that tag. Simple, fast, and completely transparent about why each tag was applied.

### Output
Two files per FOA:
- **foa.json** - Full structured data
- **foa.csv** - Flattened version for Excel

## Setup

You need Python 3.8+ and pip. Then:

```bash
pip install -r requirements.txt
```

That installs requests, BeautifulSoup, pdfplumber, and lxml.

## Usage

```bash
python main.py --url "<FOA_URL>" --out_dir ./out
```

### Working Examples (NSF)
 
These NSF URLs work reliably:
 
```bash
# NSF CAREER program
python main.py --url "https://www.nsf.gov/funding/pgm_summ.jsp?pims_id=503214" --out_dir ./output
 
# NSF Graduate Research Fellowship
python main.py --url "https://www.nsf.gov/funding/pgm_summ.jsp?pims_id=6201" --out_dir ./output

```

The `--out_dir` flag is optional. It defaults to `./out` if you don't specify.

## Sample Output

### JSON
```json
{
  "foa_id": "HHS-2024-ACF-OFA-FV-0123",
  "title": "Family Violence Prevention and Services Program",
  "agency": "Department of Health and Human Services",
  "open_date": "2024-02-01",
  "close_date": "2024-04-15",
  "eligibility": "States, tribes, local governments, nonprofits...",
  "description": "Funding for shelter and support services...",
  "award_range": "$150,000 - $500,000 per year",
  "source_url": "https://...",
  "ingestion_date": "2026-03-16T14:30:00",
  "semantic_tags": {
    "research_domains": ["social sciences", "public health"],
    "methods_approaches": ["intervention", "qualitative research"],
    "populations": ["children", "women", "rural"],
    "sponsor_themes": ["collaboration", "training", "education"]
  }
}
```

### CSV
One row with all the fields as columns. Tags are semicolon-separated so they fit in a single cell.

## Why Two Sources?
 
The project spec asked for "at least two public sources." I built support for both NSF and Grants.gov:
- **NSF** works reliably - their program pages use static HTML that scrapes cleanly
- **Grants.gov** is hit-or-miss - most pages are JavaScript-heavy and don't scrape well
 
In practice, NSF is the primary source that works consistently. Grants.gov support proves the pipeline can handle different HTML structures, but many of their pages would need a headless browser (Selenium/Playwright) to work properly. That's beyond the scope of a screening task.

## Design Choices

**Rule-Based Tags Instead of ML**

I went with exact string matching instead of embeddings or LLM calls for a few reasons:
- It's mentioned for the screening task that we have to build rule-based tagging, could have stretch but followed as mentioned, but this will be useful later.
- It's transparent. You can see exactly why a tag was applied.
- It's reproducible. Same FOA = same tags, every time.
- It's fast. No API calls, no rate limits.
- It's a baseline. Easy to compare against fancier approaches later.

The downside is it'll miss semantic variations ("AI" vs "artificial intelligence"), but the ontology includes both, and most FOAs use standard language anyway.

**Single-URL Processing**

This script processes one FOA at a time. For a production system, you'd want batch processing, but for demonstrating extraction and tagging, one-at-a-time is cleaner.

## What This Doesn't Do

- Won't catch every date format (some agencies use weird formatting)
- Might miss award amounts if they're phrased unusually
- No batch mode for scraping multiple FOAs at once
- No deduplication if the same FOA appears on multiple sites

## Plan Going Ahead for the Main Project

Things I'd add for a real system, and will talk briefly about this in the proposal:
- Sentence transformers for semantic similarity instead of just string matching
- LLM calls for tricky field extraction (some FOAs bury important info)
- Batch scraping with rate limiting
- Vector database (FAISS or Chroma) for similarity search
- Basic web UI so non-technical users can query the database
- RSS feed monitoring for new FOAs
- Add Selenium/Playwright for JavaScript rendering fixing the issue with current pipeline not able to scrape data from grants.gov API.

## Technical Stack

- Python 3.8+
- requests - fetches pages
- BeautifulSoup - parses HTML
- pdfplumber - extracts text from PDFs
- lxml - handles XML/HTML processing

Standard library stuff: argparse, json, csv, re, pathlib, datetime

## Project Structure

```
.
├── main.py              # Does the actual work
├── requirements.txt     # Dependencies
├── README.md           # You are here
└── out/                # Where outputs go
    ├── foa.json
    └── foa.csv
```

## Testing
 
I tested with NSF program pages, which work consistently. Grants.gov pages are hit-or-miss due to JavaScript rendering.

Run it on test FOAs:
```bash
python main.py --url "https://www.nsf.gov/funding/pgm_summ.jsp?pims_id=503214" --out_dir ./test_nsf
python main.py --url "https://www.nsf.gov/funding/pgm_summ.jsp?pims_id=6201" --out_dir ./test_nsf2
 
# Check the outputs
cat ./test_nsf/foa.json
cat ./test_nsf2/foa.json
```

Processing time is usually 2-5 seconds for HTML pages, longer for PDFs (5-15 seconds depending on page count).

## About This Project

This is a screening task for the HumanAI Google Summer of Code 2026 program's AI-Powered Funding Intelligence project.

**Mentors:**
- Andrya Allen (University of Alabama)
- Dr. Xinyue Ye (University of Alabama)
- Dr. Andrea Underhill (University of Alabama)

## Notes on Reproducibility

Same input URL will give you the same output every time (assuming the source page hasn't changed). The requirements.txt pins versions, the extraction rules are documented in the code, and timestamps track when data was pulled.

If the FOA page gets updated after you scrape it, obviously the data will differ on re-runs. That's not a bug.

---

Screening task for HumanAI Google Summer of Code 2026 - AI-Powered Funding Intelligence