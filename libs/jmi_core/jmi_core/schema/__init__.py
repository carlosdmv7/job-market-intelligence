"""Canonical Job Market Intelligence schema contracts."""

from __future__ import annotations

from jmi_core.schema.enrichment import JobEnrichment
from jmi_core.schema.enums import (
    PRIVATE_SOURCES,
    EmploymentType,
    JobSource,
    RemotePolicy,
    SalaryPeriod,
    Seniority,
    VisaSponsorshipStatus,
)
from jmi_core.schema.raw import BoardRead, JobPosting, compute_content_hash
from jmi_core.schema.values import Salary, VisaSponsorship

__all__ = [
    "PRIVATE_SOURCES",
    "BoardRead",
    "EmploymentType",
    "JobEnrichment",
    "JobPosting",
    "JobSource",
    "RemotePolicy",
    "Salary",
    "SalaryPeriod",
    "Seniority",
    "VisaSponsorship",
    "VisaSponsorshipStatus",
    "compute_content_hash",
]
