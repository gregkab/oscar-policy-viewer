import os
import re
import time
import logging
from datetime import datetime, timezone
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from models import Policy, Download

logger = logging.getLogger(__name__)

SOURCE_URL = "https://www.hioscar.com/clinical-guidelines/medical"
PDF_DIR = os.path.join(os.path.dirname(__file__), "pdfs")
HEADERS = {"User-Agent": "OscarGuidelineScraper/1.0 (educational project)"}


def discover_pdfs(db: Session) -> list[Policy]:
    """Scrape the source page and insert new policies (idempotent)."""
    resp = requests.get(SOURCE_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    discovered = []
    for link in soup.find_all("a", href=True):
        href = link["href"]
        text = link.get_text(strip=True)

        if text != "PDF":
            continue
        if "hioscar.com" not in href and not href.startswith("/"):
            continue

        pdf_url = urljoin(SOURCE_URL, href)

        title = _extract_title(link)
        if not title:
            title = pdf_url.split("/")[-1]

        existing = db.query(Policy).filter(Policy.pdf_url == pdf_url).first()
        if existing:
            discovered.append(existing)
            continue

        policy = Policy(
            title=title,
            pdf_url=pdf_url,
            source_page_url=SOURCE_URL,
            discovered_at=datetime.now(timezone.utc),
        )
        db.add(policy)
        discovered.append(policy)

    db.commit()
    logger.info("Discovered %d total PDF policies (%d new)", len(discovered),
                sum(1 for p in discovered if p.id is None or db.is_modified(p)))
    return discovered


def _extract_title(pdf_link) -> str:
    """Walk backwards from the PDF link to find the guideline title text."""
    parent = pdf_link.parent
    if parent:
        parent_prev = parent.find_previous_sibling()
        if parent_prev:
            text = parent_prev.get_text(strip=True)
            if text and text != "PDF":
                return text

    grandparent = parent.parent if parent else None
    if grandparent:
        full_text = grandparent.get_text(strip=True)
        title = full_text.replace("PDF", "").strip()
        if title:
            return title

    prev_elem = pdf_link.find_previous()
    if prev_elem:
        return prev_elem.get_text(strip=True)[:200]

    return ""


def download_pdfs(db: Session, delay: float = 1.0, max_retries: int = 3) -> dict:
    """Download all policy PDFs with retry and rate limiting."""
    os.makedirs(PDF_DIR, exist_ok=True)
    policies = db.query(Policy).all()
    stats = {"downloaded": 0, "skipped": 0, "failed": 0}

    for policy in policies:
        existing = db.query(Download).filter(
            Download.policy_id == policy.id,
            Download.error.is_(None),
        ).first()

        filename = _url_to_filename(policy.pdf_url)
        filepath = os.path.join(PDF_DIR, filename)

        if existing and os.path.exists(filepath):
            stats["skipped"] += 1
            continue

        status_code, error = _download_with_retry(policy.pdf_url, filepath, max_retries, delay)

        download = Download(
            policy_id=policy.id,
            stored_location=f"pdfs/{filename}",
            downloaded_at=datetime.now(timezone.utc),
            http_status=status_code,
            error=error,
        )
        db.add(download)
        db.commit()

        if error:
            stats["failed"] += 1
            logger.warning("Failed to download %s: %s", policy.pdf_url, error)
        else:
            stats["downloaded"] += 1
            logger.info("Downloaded %s", filename)

        time.sleep(delay)

    return stats


def _resolve_pdf_url(page_url: str) -> str | None:
    """Oscar pages embed PDFs in an iframe from Contentful CDN. Extract the real PDF URL."""
    try:
        resp = requests.get(page_url, headers=HEADERS, timeout=30, allow_redirects=True)
        if resp.status_code != 200:
            return None
        content_type = resp.headers.get("content-type", "")
        if "pdf" in content_type or resp.content[:5] == b"%PDF-":
            return page_url
        soup = BeautifulSoup(resp.text, "html.parser")
        for iframe in soup.find_all("iframe", src=True):
            src = iframe["src"]
            if ".pdf" in src.lower() or "ctfassets" in src.lower():
                if src.startswith("//"):
                    src = "https:" + src
                return src
    except requests.RequestException:
        pass
    return None


def _download_with_retry(url: str, filepath: str, max_retries: int, delay: float) -> tuple[int, str | None]:
    real_url = _resolve_pdf_url(url)
    if not real_url:
        return 200, "Could not resolve PDF URL from page (no iframe with PDF found)"

    last_error = None
    status_code = 0
    for attempt in range(max_retries):
        try:
            resp = requests.get(real_url, headers=HEADERS, timeout=60, allow_redirects=True)
            status_code = resp.status_code
            if resp.status_code == 200:
                content_type = resp.headers.get("content-type", "")
                if "pdf" in content_type or resp.content[:5] == b"%PDF-":
                    with open(filepath, "wb") as f:
                        f.write(resp.content)
                    return status_code, None
                else:
                    last_error = f"Not a PDF (content-type: {content_type})"
            else:
                last_error = f"HTTP {resp.status_code}"
        except requests.RequestException as e:
            last_error = str(e)
            status_code = 0

        if attempt < max_retries - 1:
            backoff = delay * (2 ** attempt)
            time.sleep(backoff)

    return status_code, last_error


def _url_to_filename(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    slug = re.sub(r"[^a-zA-Z0-9_\-.]", "_", slug)
    if not slug.endswith(".pdf"):
        slug += ".pdf"
    return slug
