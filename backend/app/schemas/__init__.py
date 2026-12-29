import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    org_name: str = Field(min_length=1, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MemberIn(BaseModel):
    email: EmailStr
    role: str


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectOut(ORM):
    id: uuid.UUID
    name: str
    description: str
    created_at: datetime


class ScanOut(ORM):
    id: uuid.UUID
    project_id: uuid.UUID
    status: str
    source_sha256: str
    error: str
    created_at: datetime
    updated_at: datetime


# Only known, well-typed policy overrides are allowed. Missing values inherit defaults.
SeverityName = Literal["info", "low", "medium", "high", "critical"]
EvidenceName = Literal["suspected", "detected", "observed", "verified"]


class BlockRules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    verified_attack_paths_at_least: int = Field(default=1, ge=1)
    finding_severity_at_least: SeverityName = "critical"
    finding_min_evidence: EvidenceName = "detected"


class WarnRules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    finding_severity_at_least: SeverityName = "high"
    finding_min_evidence: EvidenceName = "detected"
    security_gaps_at_least: int = Field(default=3, ge=1)
    observed_attack_paths_at_least: int = Field(default=1, ge=1)


class PolicyRules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    block_on: BlockRules = Field(default_factory=BlockRules)
    warn_on: WarnRules = Field(default_factory=WarnRules)
    ignore_rule_ids: list[str] = Field(default_factory=list, max_length=1000)
    ignore_categories: list[str] = Field(default_factory=list, max_length=100)
