import os
from dotenv import load_dotenv

load_dotenv()


def _parse_recipient_list(env_name: str) -> list[str]:
    return [x.strip() for x in os.getenv(env_name, "").split(",") if x.strip()]


class Settings:
    # Application settings
    app_name: str = os.getenv("APP_NAME", "Duplicate Payment AI")
    frontend_origin: str = os.getenv(
        "FRONTEND_ORIGIN", "http://localhost:5173"
    )
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "20"))

    # AI provider settings
    ai_provider: str = os.getenv("AI_PROVIDER", "nvidia").lower()
    ai_timeout_seconds: int = int(
        os.getenv("AI_TIMEOUT_SECONDS", "180")
    )

    # NVIDIA NIM settings
    nvidia_api_key: str = os.getenv("NVIDIA_API_KEY", "")
    nvidia_base_url: str = os.getenv(
        "NVIDIA_BASE_URL",
        "https://integrate.api.nvidia.com/v1"
    ).rstrip("/")
    nvidia_model: str = os.getenv("NVIDIA_MODEL", "")

    # Gmail settings
    gmail_enabled: bool = (
        os.getenv("GMAIL_ENABLED", "false").lower() == "true"
    )
    gmail_sender: str = os.getenv("GMAIL_SENDER", "")
    gmail_credentials_file: str = os.getenv(
        "GMAIL_CREDENTIALS_FILE", "credentials.json"
    )
    gmail_token_file: str = os.getenv(
        "GMAIL_TOKEN_FILE", "token.json"
    )
    gmail_recipients: list[str] = _parse_recipient_list("GMAIL_RECIPIENTS")

    # Team-based routing for the Communication Agent.
    # Each is optional; when unset, the agent falls back to gmail_recipients
    # above so existing single-recipient setups keep working unchanged.
    gmail_recipients_finance: list[str] = _parse_recipient_list("GMAIL_RECIPIENTS_FINANCE")
    gmail_recipients_ap: list[str] = _parse_recipient_list("GMAIL_RECIPIENTS_AP")
    gmail_recipients_leadership: list[str] = _parse_recipient_list("GMAIL_RECIPIENTS_LEADERSHIP")

    # Total value (sum of LIKELY_DUPLICATE transaction amounts) above which
    # leadership gets escalated, in addition to the finance team.
    leadership_escalation_threshold: float = float(
        os.getenv("LEADERSHIP_ESCALATION_THRESHOLD", "100000")
    )


settings = Settings()