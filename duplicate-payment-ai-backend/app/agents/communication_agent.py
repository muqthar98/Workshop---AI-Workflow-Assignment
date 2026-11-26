"""
Agent 3: Communication Agent
-----------------------------
Job: take the finalized report (from Agent 1 + Agent 2) and decide WHO needs
to see it and WHAT they should see, then send it.

This is the piece that was missing before: previously every result -- a
single likely duplicate or a $500,000 pattern -- went to the same fixed
mailing list with the same generic email. This agent routes by audience:

  - Finance team   : gets the full report whenever there's anything to act
                      on (duplicates_found or needs_review).
  - AP team        : gets an operational, action-oriented list of exactly
                      which groups need manual verification (NEEDS_REVIEW).
  - Leadership     : only escalated when the total value of LIKELY_DUPLICATE
                      transactions crosses LEADERSHIP_ESCALATION_THRESHOLD.

Each route is independent -- if finance's send fails, AP and leadership still
go out, and the failure is reported per-route rather than failing the whole
request (an email problem should never hide a successful analysis).

If none of GMAIL_RECIPIENTS_FINANCE / _AP / _LEADERSHIP are configured, this
agent falls back to the original single-list behavior via
gmail_service.send_analysis_email, so existing deployments keep working with
zero config changes.
"""

from decimal import Decimal, InvalidOperation

from app.config import settings
from app.services import gmail_service


class CommunicationAgent:
    name = "communication_agent"

    def run(self, report: dict, groups_by_id: dict) -> dict:
        if not settings.gmail_enabled:
            return {"enabled": False, "sent": False, "routes": [], "message": "Gmail notifications are disabled."}

        team_lists_configured = any([
            settings.gmail_recipients_finance,
            settings.gmail_recipients_ap,
            settings.gmail_recipients_leadership,
        ])

        if not team_lists_configured:
            legacy = gmail_service.send_analysis_email(report)
            return {
                "enabled": legacy.get("enabled", True),
                "sent": legacy.get("sent", False),
                "routes": [{"team": "default", **legacy}],
                **({"message": legacy["message"]} if "message" in legacy else {}),
            }

        routes = self._build_routes(report, groups_by_id)
        if not routes:
            return {"enabled": True, "sent": False, "routes": [], "message": "No recipients configured for this result."}

        results = []
        any_sent = False
        for route in routes:
            try:
                sent = gmail_service.send_email(route["recipients"], route["subject"], route["body"])
                results.append({
                    "team": route["team"],
                    "recipients": route["recipients"],
                    "sent": True,
                    "messageId": sent["messageId"],
                })
                any_sent = True
            except Exception as exc:
                results.append({
                    "team": route["team"],
                    "recipients": route["recipients"],
                    "sent": False,
                    "error": str(exc),
                })

        return {"enabled": True, "sent": any_sent, "routes": results}

    # -- routing decisions --------------------------------------------------

    def _build_routes(self, report: dict, groups_by_id: dict) -> list[dict]:
        routes = []
        status = report["status"]

        finance_recipients = settings.gmail_recipients_finance or settings.gmail_recipients
        if status in ("duplicates_found", "needs_review") and finance_recipients:
            routes.append({
                "team": "finance",
                "recipients": finance_recipients,
                "subject": gmail_service.default_subject(status),
                "body": gmail_service.default_body(report),
            })

        if status == "needs_review" and settings.gmail_recipients_ap:
            routes.append({
                "team": "accounts_payable",
                "recipients": settings.gmail_recipients_ap,
                "subject": "Action needed: verify candidate payment matches",
                "body": self._ap_body(report),
            })

        likely_value = self._likely_duplicate_value(report, groups_by_id)
        if (
            status == "duplicates_found"
            and likely_value >= Decimal(str(settings.leadership_escalation_threshold))
            and settings.gmail_recipients_leadership
        ):
            routes.append({
                "team": "leadership",
                "recipients": settings.gmail_recipients_leadership,
                "subject": f"High-value duplicate payments detected (${likely_value:,.2f})",
                "body": self._leadership_body(report, likely_value),
            })

        return routes

    # -- per-audience email bodies -------------------------------------------

    def _ap_body(self, report: dict) -> str:
        review_findings = [f for f in report["findings"] if f["classification"] == "NEEDS_REVIEW"]
        lines = [
            "The following candidate payment groups need manual verification",
            "before any action is taken. They were not confirmed as duplicates --",
            "please check transaction status, timestamps, and balances.",
            "",
        ]
        for f in review_findings:
            lines.append(f"Group {f['groupId']} (risk: {f['riskLevel']})")
            lines.append(f"  Transactions: {', '.join(f['transactionIds'])}")
            lines.append(f"  Reason: {f['reason']}")
            lines.append(f"  Recommendation: {f['recommendation']}")
            lines.append("")
        lines.append("This report is an investigation aid. Verify before any refund or reversal.")
        return "\n".join(lines)

    def _leadership_body(self, report: dict, likely_value: Decimal) -> str:
        lines = [
            f"Likely duplicate payments totaling ${likely_value:,.2f} were detected",
            f"across {report['likelyDuplicateGroups']} candidate group(s) "
            f"({report['likelyDuplicateTransactions']} transactions).",
            "",
            "AI recommendation:",
            report["finalRecommendation"],
            "",
            "This is an automated escalation because the total exceeds the configured",
            f"leadership threshold (${settings.leadership_escalation_threshold:,.2f}).",
            "The finance team has also been notified for detailed follow-up.",
            "No refunds or reversals have been automated based on this analysis.",
        ]
        return "\n".join(lines)

    # -- helpers --------------------------------------------------------------

    def _likely_duplicate_value(self, report: dict, groups_by_id: dict) -> Decimal:
        total = Decimal("0")
        for f in report["findings"]:
            if f["classification"] != "LIKELY_DUPLICATE":
                continue
            group = groups_by_id.get(f["groupId"])
            if not group:
                continue
            try:
                amount = Decimal(str(group["amount"]))
            except InvalidOperation:
                continue
            # Count the extra occurrences as the duplicated value at risk
            # (the original payment is legitimate; the repeats are the issue).
            extra_occurrences = max(group["occurrences"] - 1, 0)
            total += amount * extra_occurrences
        return total
