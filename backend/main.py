import os
import logging

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import engine, Base, get_db
from models import Policy, Download, StructuredPolicy
from scraper import discover_pdfs, download_pdfs
from structurer import structure_policies, structure_single_policy, PolicyNotFoundError, NoDownloadError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Oscar Guidelines Explorer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/policies")
def list_policies(db: Session = Depends(get_db)):
    policies = db.query(Policy).order_by(Policy.title).all()
    structured_ids = {
        sp.policy_id for sp in db.query(StructuredPolicy.policy_id).all()
    }
    download_info: dict[int, tuple[bool, str | None]] = {}
    for d in db.query(Download).all():
        if d.policy_id not in download_info or d.error is None:
            download_info[d.policy_id] = (d.error is None, d.error)

    return [
        {
            "id": p.id,
            "title": p.title,
            "pdf_url": p.pdf_url,
            "source_page_url": p.source_page_url,
            "discovered_at": p.discovered_at.isoformat() if p.discovered_at else None,
            "is_structured": p.id in structured_ids,
            "is_downloaded": download_info.get(p.id, (False, None))[0],
            "download_error": download_info.get(p.id, (False, None))[1],
        }
        for p in policies
    ]


@app.get("/api/policies/{policy_id}")
def get_policy(policy_id: int, db: Session = Depends(get_db)):
    policy = db.query(Policy).filter(Policy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    structured = db.query(StructuredPolicy).filter(
        StructuredPolicy.policy_id == policy_id
    ).first()

    download = db.query(Download).filter(
        Download.policy_id == policy_id
    ).order_by(Download.downloaded_at.desc()).first()

    return {
        "id": policy.id,
        "title": policy.title,
        "pdf_url": policy.pdf_url,
        "source_page_url": policy.source_page_url,
        "discovered_at": policy.discovered_at.isoformat() if policy.discovered_at else None,
        "download": {
            "stored_location": download.stored_location,
            "downloaded_at": download.downloaded_at.isoformat() if download.downloaded_at else None,
            "http_status": download.http_status,
            "error": download.error,
        } if download else None,
        "structured": {
            "structured_json": structured.structured_json,
            "structured_at": structured.structured_at.isoformat() if structured.structured_at else None,
            "llm_metadata": structured.llm_metadata,
            "validation_error": structured.validation_error,
        } if structured else None,
    }


@app.post("/api/discover")
def trigger_discover(db: Session = Depends(get_db)):
    policies = discover_pdfs(db)
    return {"discovered": len(policies)}


@app.post("/api/download")
def trigger_download(db: Session = Depends(get_db)):
    stats = download_pdfs(db)
    return stats


@app.post("/api/structure")
def trigger_structure(count: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)):
    stats = structure_policies(db, count=count)
    return stats


@app.post("/api/policies/{policy_id}/structure")
def trigger_structure_single(policy_id: int, db: Session = Depends(get_db)):
    try:
        return structure_single_policy(db, policy_id)
    except PolicyNotFoundError:
        raise HTTPException(status_code=404, detail="Policy not found")
    except NoDownloadError:
        raise HTTPException(status_code=400, detail="No successful download for this policy")
