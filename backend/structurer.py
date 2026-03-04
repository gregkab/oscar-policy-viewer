import os
import json
import logging
from datetime import datetime, timezone

import pdfplumber
from openai import OpenAI
from jsonschema import validate, ValidationError
from sqlalchemy.orm import Session

from models import Policy, Download, StructuredPolicy
from schema import CRITERIA_TREE_JSON_SCHEMA, OPENAI_RESPONSE_SCHEMA

logger = logging.getLogger(__name__)

PDF_DIR = os.path.join(os.path.dirname(__file__), "pdfs")


class PolicyNotFoundError(Exception):
    """Raised when a policy does not exist."""


class NoDownloadError(Exception):
    """Raised when a policy has no successful download."""

SYSTEM_PROMPT = """You are a medical policy analyst. Given the full text of an Oscar Health insurance clinical guideline PDF, extract the INITIAL medical necessity criteria and structure them as a JSON decision tree.

CRITICAL RULES:
1. Extract ONLY the INITIAL medical necessity criteria. If the document has separate "Initial" and "Continuation" sections, use ONLY the Initial section.
2. If there is no explicit Initial/Continuation distinction, extract the FIRST complete set of medical necessity criteria (typically under "Criteria for Medically Necessary Procedures" or "Clinical Indications").
3. Do NOT include revision, conversion, repair, or continuation criteria.
4. Do NOT include experimental/investigational procedures, billing codes, or references.

STRUCTURE RULES:
- Use hierarchical rule_id numbering: "1", "1.1", "1.1.1", etc.
- The root node should summarize the overall criteria requirement.
- Set operator to "AND" when ALL sub-criteria must be met.
- Set operator to "OR" when ANY sub-criteria suffices.
- Leaf nodes (no children) must have operator=null and rules=null.
- Non-leaf nodes must have an operator ("AND" or "OR") and a rules array.
- Set insurance_name to "Oscar Health".
- Set title to the guideline's full title."""


def extract_text_from_pdf(filepath: str) -> str:
    text_parts = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n\n".join(text_parts)


def structure_with_llm(text: str, client: OpenAI) -> tuple[dict, dict]:
    """Call GPT-5.2 Responses API to structure the criteria tree. Returns (result, metadata)."""
    response = client.responses.create(
        model="gpt-5.2",
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Extract the initial medical necessity criteria from this guideline:\n\n{text}"},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "criteria_tree",
                "strict": True,
                "schema": OPENAI_RESPONSE_SCHEMA["schema"],
            }
        },
    )

    result = json.loads(response.output_text)
    metadata = {
        "model": "gpt-5.2",
        "prompt_version": "v1",
        "response_id": response.id,
    }
    return result, metadata


def clean_tree(node: dict) -> dict:
    """Remove null operator/rules from leaf nodes to match oscar.json shape."""
    cleaned = {"rule_id": node["rule_id"], "rule_text": node["rule_text"]}
    if node.get("operator") and node.get("rules"):
        cleaned["operator"] = node["operator"]
        cleaned["rules"] = [clean_tree(child) for child in node["rules"]]
    return cleaned


def structure_policies(db: Session, count: int = 10) -> dict:
    """Structure at least `count` policies using the LLM pipeline."""
    client = OpenAI()

    already_structured_ids = {
        sp.policy_id for sp in db.query(StructuredPolicy.policy_id).all()
    }

    candidates = (
        db.query(Policy, Download)
        .join(Download, Download.policy_id == Policy.id)
        .filter(
            Download.error.is_(None),
            ~Policy.id.in_(already_structured_ids) if already_structured_ids else True,
        )
        .all()
    )

    cg_first = sorted(candidates, key=lambda x: (0 if "/cg" in x[1].stored_location.lower() else 1))
    to_process = cg_first[:count]

    stats = {"structured": 0, "failed": 0, "errors": []}

    for policy, download in to_process:
        filepath = os.path.join(os.path.dirname(__file__), download.stored_location)
        if not os.path.exists(filepath):
            stats["failed"] += 1
            stats["errors"].append(f"{policy.title}: file not found at {filepath}")
            continue

        try:
            logger.info("Extracting text from %s", download.stored_location)
            text = extract_text_from_pdf(filepath)
            if len(text.strip()) < 100:
                raise ValueError("Extracted text too short — likely a scan or image PDF")

            logger.info("Calling LLM for %s", policy.title)
            result, metadata = structure_with_llm(text, client)

            cleaned = {
                "title": result["title"],
                "insurance_name": result["insurance_name"],
                "rules": clean_tree(result["rules"]),
            }

            validation_error = None
            try:
                validate(instance=cleaned, schema=CRITERIA_TREE_JSON_SCHEMA)
            except ValidationError as ve:
                validation_error = str(ve.message)
                logger.warning("Validation issue for %s: %s", policy.title, validation_error)

            sp = StructuredPolicy(
                policy_id=policy.id,
                extracted_text=text,
                structured_json=cleaned,
                structured_at=datetime.now(timezone.utc),
                llm_metadata=metadata,
                validation_error=validation_error,
            )
            db.add(sp)
            db.commit()
            stats["structured"] += 1
            logger.info("Structured: %s", policy.title)

        except Exception as e:
            db.rollback()
            stats["failed"] += 1
            stats["errors"].append(f"{policy.title}: {str(e)}")
            logger.error("Failed to structure %s: %s", policy.title, e)

    return stats


def structure_single_policy(db: Session, policy_id: int) -> dict:
    """Structure a single policy by ID. Returns {"status": "ok", "validation_error": ...}.
    Raises PolicyNotFoundError or NoDownloadError for invalid requests."""
    policy = db.query(Policy).filter(Policy.id == policy_id).first()
    if not policy:
        raise PolicyNotFoundError("Policy not found")

    download = db.query(Download).filter(
        Download.policy_id == policy_id, Download.error.is_(None)
    ).first()
    if not download:
        raise NoDownloadError("No successful download for this policy")

    existing = db.query(StructuredPolicy).filter(StructuredPolicy.policy_id == policy_id).first()
    if existing:
        db.delete(existing)
        db.commit()

    filepath = os.path.join(os.path.dirname(__file__), download.stored_location)
    text = extract_text_from_pdf(filepath)

    client = OpenAI()
    result, metadata = structure_with_llm(text, client)

    cleaned = {
        "title": result["title"],
        "insurance_name": result["insurance_name"],
        "rules": clean_tree(result["rules"]),
    }

    validation_error = None
    try:
        validate(instance=cleaned, schema=CRITERIA_TREE_JSON_SCHEMA)
    except ValidationError as ve:
        validation_error = str(ve.message)

    sp = StructuredPolicy(
        policy_id=policy.id,
        extracted_text=text,
        structured_json=cleaned,
        structured_at=datetime.now(timezone.utc),
        llm_metadata=metadata,
        validation_error=validation_error,
    )
    db.add(sp)
    db.commit()

    return {"status": "ok", "validation_error": validation_error}
