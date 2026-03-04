from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from database import Base


class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(Text, nullable=False)
    pdf_url = Column(Text, nullable=False, unique=True)
    source_page_url = Column(Text, nullable=False)
    discovered_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Download(Base):
    __tablename__ = "downloads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    policy_id = Column(Integer, ForeignKey("policies.id"), nullable=False)
    stored_location = Column(Text, nullable=False)
    downloaded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    http_status = Column(Integer)
    error = Column(Text, nullable=True)


class StructuredPolicy(Base):
    __tablename__ = "structured_policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    policy_id = Column(Integer, ForeignKey("policies.id"), nullable=False, unique=True)
    extracted_text = Column(Text, nullable=False)
    structured_json = Column(JSON, nullable=False)
    structured_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    llm_metadata = Column(JSON, nullable=False)
    validation_error = Column(Text, nullable=True)
