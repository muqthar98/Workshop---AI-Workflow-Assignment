"""
Orchestrator
------------
Runs the three agents in a fixed sequential pipeline and assembles the final
API response. This is the only place that knows the full flow; each agent
only knows its own job and the shape of its own input/output.

    DetectionAgent --> AnalysisAgent --> build_metrics --> CommunicationAgent

An email failure is caught here (not inside the agent) so that a successful
analysis is never discarded just because a notification couldn't be sent.
"""

from app.config import settings
from app.services.metrics import build_metrics
from app.agents.detection_agent import DetectionAgent
from app.agents.analysis_agent import AnalysisAgent
from app.agents.communication_agent import CommunicationAgent


async def run_pipeline(transactions: list[dict]) -> dict:
    detection = DetectionAgent()
    analysis = AnalysisAgent()
    communication = CommunicationAgent()

    base = detection.run(transactions)
    ai = await analysis.run(base["duplicateGroupsData"])
    report = build_metrics(base, ai)

    groups_by_id = {g["groupId"]: g for g in base["duplicateGroupsData"]}

    try:
        email_result = communication.run(report, groups_by_id)
    except Exception as exc:
        email_result = {"enabled": settings.gmail_enabled, "sent": False, "routes": [], "error": str(exc)}

    report["emailNotification"] = email_result
    return report
