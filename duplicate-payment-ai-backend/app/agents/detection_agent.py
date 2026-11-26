"""
Agent 1: Detection Agent
------------------------
Job: scan the uploaded transactions and flag *candidate* duplicate groups.

This agent makes no judgment about whether a candidate group is actually a
duplicate payment -- it only applies deterministic matching rules (same
Comments, Src Agent Code, Dest Agent Code, Amount). Keeping this agent narrow
means its output is cheap, fast, and 100% explainable, and it reduces false
negatives feeding the Analysis Agent (better to over-flag candidates here and
let Agent 2 rule them out than to silently drop a real duplicate).

Input:  list[dict]            raw transaction rows from the CSV
Output: dict                  candidate groups + skipped rows + counts
                               (see duplicate_detector.detect_candidate_groups
                               for the exact shape)
"""

from app.services.duplicate_detector import detect_candidate_groups


class DetectionAgent:
    name = "detection_agent"

    def run(self, transactions: list[dict]) -> dict:
        return detect_candidate_groups(transactions)
