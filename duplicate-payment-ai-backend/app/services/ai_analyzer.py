
import json
import asyncio
import random
import re
import httpx

from app.config import settings
from app.schemas import AIAnalysis, Finding


SYSTEM_PROMPT = """
You are a careful financial transaction investigation assistant.

The CSV Trans ID is unique and MUST NOT be used as a duplicate matching key.

Candidate groups were created using:
Comments, Src Agent Code, Dest Agent Code, and Amount.

Classify each candidate group as:
- LIKELY_DUPLICATE
- NEEDS_REVIEW
- NOT_DUPLICATE

Use Trans Type, Result Description, Request Time, Response Time,
Opening Balance, and Closing Balance as supporting evidence.

Identical matching fields alone do not prove a duplicate payment.

Never recommend automatic refunds, reversals, or payment cancellation.

Return only valid JSON matching the requested schema.
Include exactly one finding for every supplied group.
If evidence is insufficient, use NEEDS_REVIEW.
"""


def _fallback(groups: list[dict], reason: str) -> AIAnalysis:
    return AIAnalysis(
        summary=f"Groq AI analysis was unavailable or invalid: {reason}",
        findings=[
            Finding(
                groupId=g["groupId"],
                transactionIds=[
                    str(t.get("transId", ""))
                    for t in g["transactions"]
                ],
                classification="NEEDS_REVIEW",
                riskLevel="MEDIUM",
                reason=(
                    "The group requires human verification because "
                    "AI classification was unavailable."
                ),
                recommendation=(
                    "Review transaction status, timestamps, and "
                    "balance changes before taking action."
                )
            )
            for g in groups
        ],
        finalRecommendation=(
            "Manually review all candidate groups. "
            "Do not issue automatic refunds or reversals."
        )
    )


def _build_prompt(groups: list[dict]) -> dict:
    return {
        "task": "Classify every candidate duplicate transaction group.",
        "required_json_shape": {
            "summary": "string",
            "findings": [
                {
                    "groupId": "string",
                    "transactionIds": ["string"],
                    "classification": (
                        "LIKELY_DUPLICATE | NEEDS_REVIEW | NOT_DUPLICATE"
                    ),
                    "riskLevel": "HIGH | MEDIUM | LOW",
                    "reason": "string",
                    "recommendation": "string"
                }
            ],
            "finalRecommendation": "string"
        },
        "instructions": [
            "Return exactly one finding for every supplied group.",
            "Preserve each original groupId.",
            "Use only transaction IDs belonging to that group.",
            "Do not classify transactions as duplicates based only on matching fields.",
            "Use NEEDS_REVIEW when evidence is insufficient.",
            "Never recommend automatic refunds or reversals."
        ],
        "groups": groups
    }


def _parse_reset_seconds(value: str | None) -> float | None:
    """Parse Groq reset values such as 5s, 1m30s, or 500ms."""

    if not value:
        return None

    matches = re.findall(
        r"(\d+(?:\.\d+)?)(ms|s|m|h)",
        value.lower()
    )

    if not matches:
        return None

    total = 0.0

    for amount, unit in matches:
        number = float(amount)

        if unit == "ms":
            total += number / 1000
        elif unit == "s":
            total += number
        elif unit == "m":
            total += number * 60
        elif unit == "h":
            total += number * 3600

    return total if total > 0 else None


def _get_retry_delay(response: httpx.Response, attempt: int) -> float:
    """Determine how long to wait before retrying a Groq request."""

    retry_after = response.headers.get("retry-after")

    if retry_after:
        try:
            return max(float(retry_after), 1)
        except ValueError:
            parsed = _parse_reset_seconds(retry_after)
            if parsed:
                return parsed

    # Check Groq token and request reset headers.
    token_reset = _parse_reset_seconds(
        response.headers.get("x-ratelimit-reset-tokens")
    )

    request_reset = _parse_reset_seconds(
        response.headers.get("x-ratelimit-reset-requests")
    )

    reset_values = [
        value for value in [token_reset, request_reset]
        if value is not None
    ]

    if reset_values:
        return max(reset_values)

    # Exponential backoff when reset headers are unavailable.
    return min(5 * (2 ** attempt), 60)


async def _analyze_with_groq(
    groups: list[dict],
    max_retries: int = 4
) -> AIAnalysis:

    if not settings.groq_api_key:
        raise ValueError("GROQ_API_KEY is missing in the .env file.")

    prompt = _build_prompt(groups)

    request_data = {
        "model": settings.groq_model,
        "temperature": 0.1,
        "response_format": {
            "type": "json_object"
        },
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": json.dumps(
                    prompt,
                    ensure_ascii=False
                )
            }
        ]
    }

    async with httpx.AsyncClient(
        timeout=settings.ai_timeout_seconds
    ) as client:

        for attempt in range(max_retries + 1):

            response = await client.post(
                f"{settings.groq_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json"
                },
                json=request_data
            )

            if response.status_code == 429:

                print("\n========== GROQ RATE LIMIT ==========")
                print("Groq returned HTTP 429")
                print("Response:", response.text)

                print(
                    "Remaining requests:",
                    response.headers.get(
                        "x-ratelimit-remaining-requests"
                    )
                )

                print(
                    "Remaining tokens:",
                    response.headers.get(
                        "x-ratelimit-remaining-tokens"
                    )
                )

                print(
                    "Request reset:",
                    response.headers.get(
                        "x-ratelimit-reset-requests"
                    )
                )

                print(
                    "Token reset:",
                    response.headers.get(
                        "x-ratelimit-reset-tokens"
                    )
                )

                print("====================================\n")

                if attempt >= max_retries:
                    raise RuntimeError(
                        "Groq rate limit persisted after "
                        f"{max_retries} retries. Response: {response.text}"
                    )

                wait_seconds = _get_retry_delay(response, attempt)

                # Do not keep a request waiting indefinitely.
                if wait_seconds > 120:
                    raise RuntimeError(
                        f"Groq rate limit requires approximately "
                        f"{wait_seconds:.1f} seconds before retrying. "
                        "Retry the analysis after the quota resets."
                    )

                wait_seconds += random.uniform(0.5, 1.5)

                print(
                    f"Retrying Groq in {wait_seconds:.1f} seconds. "
                    f"Attempt {attempt + 1}/{max_retries}"
                )

                await asyncio.sleep(wait_seconds)
                continue

            response.raise_for_status()

            content = response.json()["choices"][0]["message"]["content"]

            parsed = json.loads(content)

            return AIAnalysis.model_validate(parsed)

    raise RuntimeError("Groq analysis failed after all retry attempts.")

async def _analyze_with_nvidia(groups: list[dict], max_retries: int = 2) -> AIAnalysis:

    if not settings.nvidia_api_key:
        raise ValueError("NVIDIA_API_KEY is missing in the .env file.")

    if not settings.nvidia_model:
        raise ValueError("NVIDIA_MODEL is missing in the .env file.")

    prompt = _build_prompt(groups)

    async with httpx.AsyncClient(
        timeout=settings.ai_timeout_seconds
    ) as client:

        response = await client.post(
            f"{settings.nvidia_base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.nvidia_api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": settings.nvidia_model,
                "temperature": 0.1,
                "max_tokens": 4096,
                "response_format": {
                    "type": "json_object"
                },
                "messages": [
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            prompt,
                            ensure_ascii=False
                        )
                    }
                ]
            }
        )

        response.raise_for_status()

        content = response.json()["choices"][0]["message"]["content"]

    parsed = json.loads(content)

    return AIAnalysis.model_validate(parsed)


def _chunk_groups(
    groups: list[dict],
    max_groups: int = 3,
    max_payload_bytes: int = 30000
) -> list[list[dict]]:

    batches = []
    current_batch = []

    for group in groups:

        test_batch = current_batch + [group]

        payload_size = len(
            json.dumps(
                test_batch,
                ensure_ascii=False
            ).encode("utf-8")
        )

        if current_batch and (
            len(test_batch) > max_groups
            or payload_size > max_payload_bytes
        ):
            batches.append(current_batch)
            current_batch = [group]
        else:
            current_batch = test_batch

        single_group_size = len(
            json.dumps(
                [group],
                ensure_ascii=False
            ).encode("utf-8")
        )

        if single_group_size > max_payload_bytes:
            raise ValueError(
                f"Candidate group {group['groupId']} is too large "
                f"({single_group_size} bytes). "
                "It needs transaction-level splitting."
            )

    if current_batch:
        batches.append(current_batch)

    return batches


async def analyze_groups(groups: list[dict]) -> AIAnalysis:

    if not groups:
        return AIAnalysis(
            summary="No candidate duplicate groups were identified.",
            findings=[],
            finalRecommendation=(
                "No candidate groups require investigation."
            )
        )

    try:

        batches = _chunk_groups(groups)

        print("\n========== NVIDIA ANALYSIS ==========")
        print("Total candidate groups:", len(groups))
        print("Total Nvidia batches:", len(batches))
        print("==================================\n")

        all_findings = []
        summaries = []
        recommendations = []

        for index, batch in enumerate(batches, start=1):

            print(
                f"Sending Nvidia batch {index}/{len(batches)} "
                f"containing {len(batch)} groups..."
            )

            try:

                ai = await _analyze_with_nvidia(batch)

                print(
                    f"Nvidia batch {index} completed successfully."
                )

                summaries.append(ai.summary)
                recommendations.append(ai.finalRecommendation)

                by_id = {
                    g["groupId"]: g
                    for g in batch
                }

                received = {
                    f.groupId: f
                    for f in ai.findings
                    if f.groupId in by_id
                }

                for group in batch:

                    finding = received.get(group["groupId"])

                    valid_ids = {
                        str(t.get("transId", ""))
                        for t in group["transactions"]
                    }

                    if finding is None:

                        finding = _fallback(
                            [group],
                            "Nvidia omitted a candidate group"
                        ).findings[0]

                    else:

                        finding.transactionIds = [
                            transaction_id
                            for transaction_id in finding.transactionIds
                            if transaction_id in valid_ids
                        ]

                        if not finding.transactionIds:
                            finding.transactionIds = sorted(valid_ids)

                    all_findings.append(finding)

            except Exception as batch_error:

                print(
                    f"Nvidia batch {index} failed: {batch_error}"
                )

                fallback = _fallback(
                    batch,
                    str(batch_error)
                )

                all_findings.extend(fallback.findings)
                summaries.append(fallback.summary)
                recommendations.append(
                    fallback.finalRecommendation
                )

        print("\n========== ANALYSIS SUMMARY ==========")
        print("Total findings:", len(all_findings))
        print(
            "AI classified:",
            sum(
                1 for f in all_findings
                if not f.reason.startswith(
                    "The group requires human verification"
                )
            )
        )
        print("======================================\n")

        return AIAnalysis(
            summary=" ".join(summaries),
            findings=all_findings,
            finalRecommendation=" ".join(recommendations)
        )

    except Exception as exc:

        import traceback
        traceback.print_exc()

        return _fallback(groups, str(exc))
