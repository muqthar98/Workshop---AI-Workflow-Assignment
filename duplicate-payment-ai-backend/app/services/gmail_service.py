import base64
from email.message import EmailMessage
from pathlib import Path
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from app.config import settings

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

def _gmail_service():
    creds = None
    token_path = Path(settings.gmail_token_file)
    credentials_path = Path(settings.gmail_credentials_file)

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    if not creds or not creds.valid:
        if not credentials_path.exists():
            raise FileNotFoundError(
                f"Gmail OAuth credentials file not found: {credentials_path.resolve()}"
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
        creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    return build("gmail", "v1", credentials=creds, cache_discovery=False)

def send_email(to: list[str], subject: str, body: str) -> dict:
    """Generic, low-level send: build one message and send it via the Gmail API.

    This is the primitive the Communication Agent calls once per team/route.
    It knows nothing about report structure, classifications, or routing --
    that logic lives in app.agents.communication_agent.
    """
    if not to:
        raise ValueError("No recipients supplied for this email.")

    message = EmailMessage()
    message["To"] = ", ".join(to)
    message["From"] = settings.gmail_sender or "me"
    message["Subject"] = subject
    message.set_content(body)

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    service = _gmail_service()
    result = service.users().messages().send(userId="me", body={"raw": raw}).execute()
    return {"messageId": result.get("id")}


def default_subject(status: str) -> str:
    subject_map = {
        "duplicates_found": "Action required: likely duplicate payments detected",
        "needs_review": "Finance review required: candidate payment matches",
        "no_duplicates": "Payment analysis completed: no likely duplicates",
    }
    return subject_map.get(status, "Payment analysis report")


def default_body(report: dict) -> str:
    lines = [
        f"Status: {report['status']}",
        f"Transactions analyzed: {report['totalTransactions']}",
        f"Candidate groups detected: {report['duplicateGroupsDetected']}",
        f"Likely duplicate groups: {report['likelyDuplicateGroups']}",
        f"Groups requiring review: {report['reviewRequiredGroups']}",
        f"Groups classified not duplicate: {report['notDuplicateGroups']}",
        f"Extra candidate rows (not confirmed duplicates): {report['extraDuplicateCount']}",
        "",
        "AI recommendation:",
        report["finalRecommendation"],
        "",
        "This report is an investigation aid. Verify transactions before any refund or reversal."
    ]
    return "\n".join(lines)


def send_analysis_email(report: dict) -> dict:
    """Legacy single-recipient send path, kept for backward compatibility.

    Used by the Communication Agent only as a fallback when no team-specific
    recipient lists (GMAIL_RECIPIENTS_FINANCE / _AP / _LEADERSHIP) are
    configured, so existing .env setups keep working unchanged.
    """
    if not settings.gmail_enabled:
        return {"enabled": False, "sent": False, "message": "Gmail notifications are disabled."}
    if not settings.gmail_recipients:
        return {"enabled": True, "sent": False, "message": "No Gmail recipients configured."}

    result = send_email(
        settings.gmail_recipients,
        default_subject(report["status"]),
        default_body(report),
    )
    return {"enabled": True, "sent": True, "messageId": result["messageId"]}
