from typing import Literal
from pydantic import BaseModel, Field

Classification = Literal["LIKELY_DUPLICATE", "NEEDS_REVIEW", "NOT_DUPLICATE"]

class Finding(BaseModel):
    groupId: str
    transactionIds: list[str] = Field(default_factory=list)
    classification: Classification
    riskLevel: Literal["HIGH", "MEDIUM", "LOW"]
    reason: str
    recommendation: str

class AIAnalysis(BaseModel):
    summary: str = ""
    findings: list[Finding] = Field(default_factory=list)
    finalRecommendation: str = ""

class AnalysisResponse(BaseModel):
    status: Literal["duplicates_found", "needs_review", "no_duplicates"]
    totalTransactions: int
    duplicateGroupsDetected: int
    duplicateGroupsAnalyzed: int
    likelyDuplicateGroups: int
    reviewRequiredGroups: int
    notDuplicateGroups: int
    likelyDuplicateTransactions: int
    reviewRequiredTransactions: int
    extraDuplicateCount: int
    skippedTransactions: int
    duplicatesFound: bool
    findings: list[Finding]
    finalRecommendation: str
    summary: str
    emailNotification: dict | None = None
