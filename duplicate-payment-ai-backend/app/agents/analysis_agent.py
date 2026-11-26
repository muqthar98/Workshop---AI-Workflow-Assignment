"""
Agent 2: Analysis (Validation) Agent
-------------------------------------
Job: take the candidate groups from the Detection Agent and make the actual
judgment call -- is this a real duplicate payment, something that needs a
human to review, or a false positive (legitimate repeat charge, reversal,
different approver, etc.)?

This is where the model reasoning lives. It's kept separate from detection so
that: (a) the matching rules in Agent 1 can be tuned without touching the
classification logic, and (b) failures here (LLM timeout, rate limit,
malformed JSON) degrade safely to NEEDS_REVIEW instead of silently dropping a
group -- see ai_analyzer._fallback.

Input:  list[dict]     candidate groups from DetectionAgent
                        ("duplicateGroupsData")
Output: AIAnalysis      summary + one Finding per group + finalRecommendation
"""

from app.services.ai_analyzer import analyze_groups
from app.schemas import AIAnalysis


class AnalysisAgent:
    name = "analysis_agent"

    async def run(self, groups: list[dict]) -> AIAnalysis:
        return await analyze_groups(groups)
