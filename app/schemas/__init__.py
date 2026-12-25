from typing import Any, Literal
from pydantic import BaseModel, Field, ConfigDict

class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=160)

class MessageCreate(BaseModel):
    clientMessageId: str = Field(min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=20000)
    resourceIds: list[str] = Field(default_factory=list, max_length=20)

class BriefPatch(BaseModel):
    content: dict[str, Any]
    expectedVersion: int | None = None

class Finding(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=300)
    category: str = Field(min_length=1, max_length=100)
    sourceType: Literal["profile", "document", "image", "website", "search", "user_answer"]
    observation: str = Field(min_length=1, max_length=3000)
    possibleIssue: str | None = Field(default=None, max_length=2000)
    businessImpact: str | None = Field(default=None, max_length=2000)
    evidenceIds: list[str] = Field(default_factory=list, max_length=50)
    confidence: Literal["high", "medium", "low"]
    limitations: str = Field(max_length=3000)
    recommendation: str = Field(max_length=3000)

class ProjectBrief(BaseModel):
    title: str | None = None
    problem: str | None = None
    desiredOutcome: str | None = None
    scope: str | None = None
    category: str | None = None
    skills: list[str] = Field(default_factory=list, max_length=100)
    deliverables: list[str] = Field(default_factory=list, max_length=100)
    requirements: list[str] = Field(default_factory=list, max_length=100)
    budget: str | None = None
    timeline: str | None = None
    creativesRequired: list[str] = Field(default_factory=list, max_length=100)

class FinalOutput(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    findings: list[Finding] = Field(default_factory=list, max_length=30)
    followUpQuestions: list[str] = Field(default_factory=list, max_length=2)
    budget: str | None = None
    timeline: str | None = None
    confidence: Literal["low", "medium", "high"] = "medium"
    briefUpdate: dict[str, Any] | None = None

class ToolResult(BaseModel):
    status: Literal["ok", "unreadable", "blocked", "too_large", "timeout", "error"]
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

class AuthContext(BaseModel):
    user_id: str
    business_id: str
    jti: str
    allowed_tools: list[str]
    token_exp: int
    model_config = ConfigDict(frozen=True)
