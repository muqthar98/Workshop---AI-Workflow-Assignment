from app.schemas import AIAnalysis

def build_metrics(base: dict, ai: AIAnalysis) -> dict:
    groups = {g["groupId"]: g for g in base["duplicateGroupsData"]}
    findings = ai.findings

    likely = [f for f in findings if f.classification == "LIKELY_DUPLICATE"]
    review = [f for f in findings if f.classification == "NEEDS_REVIEW"]
    not_duplicate = [f for f in findings if f.classification == "NOT_DUPLICATE"]

    def transaction_count(items):
        return sum(groups[f.groupId]["occurrences"] for f in items if f.groupId in groups)

    # Extra candidate rows is a deterministic matching metric, not confirmed fraud/duplicates.
    if likely:
        status = "duplicates_found"
    elif review:
        status = "needs_review"
    else:
        status = "no_duplicates"

    return {
        "status": status,
        "totalTransactions": base["totalTransactions"],
        "duplicateGroupsDetected": base["duplicateGroups"],
        "duplicateGroupsAnalyzed": len(findings),
        "likelyDuplicateGroups": len(likely),
        "reviewRequiredGroups": len(review),
        "notDuplicateGroups": len(not_duplicate),
        "likelyDuplicateTransactions": transaction_count(likely),
        "reviewRequiredTransactions": transaction_count(review),
        "extraDuplicateCount": base["extraDuplicateCount"],
        "skippedTransactions": base["skippedTransactions"],
        "duplicatesFound": len(likely) > 0,
        "findings": [f.model_dump() for f in findings],
        "finalRecommendation": ai.finalRecommendation,
        "summary": ai.summary,
    }
