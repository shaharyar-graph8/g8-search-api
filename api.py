#!/usr/bin/env python3
"""FastAPI for Meilisearch settings management"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import requests
import os

app = FastAPI(title="Intent Search Settings API", version="1.0")

# Get directory of this script
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Config (from environment variables)
MEILISEARCH_URL = os.environ.get('MEILISEARCH_URL', 'https://meilisearch-production-2c6e.up.railway.app')
MEILISEARCH_KEY = os.environ.get('MEILISEARCH_KEY', 'graph8-meilisearch')
INDEX_NAME = os.environ.get('INDEX_NAME', 'intent_pages')

headers = {
    'Authorization': f'Bearer {MEILISEARCH_KEY}',
    'Content-Type': 'application/json'
}

# Available fields for searchable attributes
AVAILABLE_FIELDS = [
    'title',
    'h1',
    'h2',
    'h3',
    'meta_description',
    'url_path',
    'domain_root',
    'content_head',
    'url'
]

# Meilisearch ranking rules (in order)
DEFAULT_RANKING_RULES = [
    'words',        # Number of query terms in the document
    'typo',         # Fewer typos = better
    'proximity',    # Closer query terms = better
    'attribute',    # Position in searchableAttributes list
    'sort',         # Custom sort
    'exactness'     # More exact matches = better
]

# Models
class SearchableAttributesUpdate(BaseModel):
    attributes: List[str]

class RankingRulesUpdate(BaseModel):
    rules: List[str]

class TypoToleranceUpdate(BaseModel):
    enabled: bool = True
    min_word_size_one_typo: int = 5
    min_word_size_two_typos: int = 9
    disable_on_words: List[str] = []
    disable_on_attributes: List[str] = []

class SearchRequest(BaseModel):
    query: str
    limit: int = 10

# Endpoints

@app.get("/")
def root():
    """Serve combined app.html"""
    with open(os.path.join(BASE_DIR, "app.html"), "r") as f:
        return HTMLResponse(content=f.read())

@app.get("/search", response_class=HTMLResponse)
def search_page():
    """Serve search.html"""
    with open(os.path.join(BASE_DIR, "search.html"), "r") as f:
        content = f.read()
    # Update API URL to use relative path
    content = content.replace("'http://localhost:8000'", "''")
    return HTMLResponse(content=content)

@app.get("/settings-ui", response_class=HTMLResponse)
def settings_page():
    """Serve settings.html"""
    with open(os.path.join(BASE_DIR, "settings.html"), "r") as f:
        content = f.read()
    # Update API URL to use relative path
    content = content.replace("'http://localhost:8000'", "''")
    return HTMLResponse(content=content)

@app.get("/api")
def api_info():
    """API info"""
    return {
        "name": "Intent Search Settings API",
        "meilisearch_url": MEILISEARCH_URL,
        "index": INDEX_NAME,
        "pages": {
            "/search": "Search page",
            "/settings-ui": "Settings management UI"
        },
        "endpoints": {
            "GET /stats": "Index statistics",
            "GET /settings": "Current settings",
            "GET /settings/searchable-attributes": "Current searchable attributes",
            "PUT /settings/searchable-attributes": "Update searchable attributes order",
            "GET /settings/ranking-rules": "Current ranking rules",
            "PUT /settings/ranking-rules": "Update ranking rules",
            "GET /settings/typo-tolerance": "Current typo tolerance",
            "PUT /settings/typo-tolerance": "Update typo tolerance",
            "POST /search": "Search with current settings",
            "GET /available-fields": "List available fields",
            "GET /available-ranking-rules": "List available ranking rules"
        }
    }

@app.get("/stats")
def get_stats():
    """Get index statistics"""
    r = requests.get(f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/stats', headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return r.json()

@app.get("/settings")
def get_all_settings():
    """Get all current settings"""
    r = requests.get(f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings', headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return r.json()

@app.get("/available-fields")
def get_available_fields():
    """List available fields for searchable attributes"""
    return {
        "available_fields": AVAILABLE_FIELDS,
        "description": "Fields are listed in suggested priority order. First field has highest weight."
    }

@app.get("/available-ranking-rules")
def get_available_ranking_rules():
    """List available ranking rules with descriptions"""
    return {
        "default_rules": DEFAULT_RANKING_RULES,
        "descriptions": {
            "words": "Number of query terms in document. More matches = higher rank.",
            "typo": "Fewer typos = higher rank. 'pricing' exact > 'prising' with typo.",
            "proximity": "Query terms closer together = higher rank. 'salesforce pricing' close > far apart.",
            "attribute": "Match in higher priority field = higher rank. title > h1 > content.",
            "sort": "Custom sort order (if defined).",
            "exactness": "More exact matches = higher rank. Exact word > prefix > partial."
        },
        "custom_rules": [
            "sort:field_name:asc",
            "sort:field_name:desc"
        ]
    }

# Searchable Attributes

@app.get("/settings/searchable-attributes")
def get_searchable_attributes():
    """Get current searchable attributes order"""
    r = requests.get(f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings/searchable-attributes', headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return {
        "current_order": r.json(),
        "note": "Fields are ordered by priority. First field has highest weight.",
        "available_fields": AVAILABLE_FIELDS
    }

@app.put("/settings/searchable-attributes")
def update_searchable_attributes(update: SearchableAttributesUpdate):
    """Update searchable attributes order (priority/weight)"""
    # Validate fields
    invalid = [f for f in update.attributes if f not in AVAILABLE_FIELDS]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Invalid fields: {invalid}. Available: {AVAILABLE_FIELDS}")

    r = requests.put(
        f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings/searchable-attributes',
        headers=headers,
        json=update.attributes
    )
    if r.status_code not in [200, 202]:
        raise HTTPException(status_code=r.status_code, detail=r.text)

    return {
        "status": "updating",
        "new_order": update.attributes,
        "task": r.json()
    }

# Ranking Rules

@app.get("/settings/ranking-rules")
def get_ranking_rules():
    """Get current ranking rules"""
    r = requests.get(f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings/ranking-rules', headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return {
        "current_rules": r.json(),
        "default_rules": DEFAULT_RANKING_RULES
    }

@app.put("/settings/ranking-rules")
def update_ranking_rules(update: RankingRulesUpdate):
    """Update ranking rules order"""
    r = requests.put(
        f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings/ranking-rules',
        headers=headers,
        json=update.rules
    )
    if r.status_code not in [200, 202]:
        raise HTTPException(status_code=r.status_code, detail=r.text)

    return {
        "status": "updating",
        "new_rules": update.rules,
        "task": r.json()
    }

# Typo Tolerance

@app.get("/settings/typo-tolerance")
def get_typo_tolerance():
    """Get current typo tolerance settings"""
    r = requests.get(f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings/typo-tolerance', headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return r.json()

@app.put("/settings/typo-tolerance")
def update_typo_tolerance(update: TypoToleranceUpdate):
    """Update typo tolerance settings"""
    payload = {
        "enabled": update.enabled,
        "minWordSizeForTypos": {
            "oneTypo": update.min_word_size_one_typo,
            "twoTypos": update.min_word_size_two_typos
        },
        "disableOnWords": update.disable_on_words,
        "disableOnAttributes": update.disable_on_attributes
    }

    r = requests.patch(
        f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/settings/typo-tolerance',
        headers=headers,
        json=payload
    )
    if r.status_code not in [200, 202]:
        raise HTTPException(status_code=r.status_code, detail=r.text)

    return {
        "status": "updating",
        "new_settings": payload,
        "task": r.json()
    }

# Search

@app.post("/search")
def search(req: SearchRequest):
    """Search with current settings"""
    r = requests.post(
        f'{MEILISEARCH_URL}/indexes/{INDEX_NAME}/search',
        headers=headers,
        json={
            "q": req.query,
            "limit": req.limit,
            "attributesToRetrieve": ["doc_id", "url", "title", "h1", "domain_root", "content_head"],
            "attributesToHighlight": ["title", "content_head"]
        }
    )
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)

    data = r.json()
    return {
        "query": req.query,
        "processingTimeMs": data.get("processingTimeMs"),
        "estimatedTotalHits": data.get("estimatedTotalHits"),
        "hits": data.get("hits", [])
    }

# Tasks status

@app.get("/tasks")
def get_tasks():
    """Get recent tasks (to check if settings updates completed)"""
    r = requests.get(f'{MEILISEARCH_URL}/tasks?limit=10', headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return r.json()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
