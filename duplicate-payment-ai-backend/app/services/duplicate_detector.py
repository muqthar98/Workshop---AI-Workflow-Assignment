import re
from decimal import Decimal, InvalidOperation

MATCH_FIELDS = ("Comments", "Src Agent Code", "Dest Agent Code", "Amount")

def normalize_text(value) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())

def normalize_amount(value) -> str | None:
    raw = str(value or "").strip()
    raw = raw.replace(",", "").replace("₹", "").replace("$", "").replace(" ", "")
    if not raw:
        return None
    try:
        return str(Decimal(raw).quantize(Decimal("0.01")))
    except InvalidOperation:
        return None

def detect_candidate_groups(transactions: list[dict]) -> dict:
    buckets: dict[tuple, list[dict]] = {}
    skipped_records = []

    for index, txn in enumerate(transactions):
        comments = normalize_text(txn.get("Comments"))
        src = normalize_text(txn.get("Src Agent Code"))
        dest = normalize_text(txn.get("Dest Agent Code"))
        amount = normalize_amount(txn.get("Amount"))

        if not comments or not src or not dest or amount is None:
            skipped_records.append({
                "transId": txn.get("Trans ID", ""),
                "rowNumber": index + 2,
                "reason": "Missing matching field or invalid amount"
            })
            continue

        key = (comments, src, dest, amount)
        buckets.setdefault(key, []).append(txn)

    groups = []
    for group_index, (key, rows) in enumerate(buckets.items(), start=1):
        if len(rows) < 2:
            continue
        groups.append({
            "groupId": f"G{group_index:04d}",
            "comments": rows[0].get("Comments", ""),
            "srcAgentCode": rows[0].get("Src Agent Code", ""),
            "destAgentCode": rows[0].get("Dest Agent Code", ""),
            "amount": key[3],
            "occurrences": len(rows),
            "transactions": [
                {
                    "transId": r.get("Trans ID", ""),
                    "transType": r.get("Trans Type", ""),
                    "amount": r.get("Amount", ""),
                    "resultDescription": r.get("Result Description", ""),
                    "requestTime": r.get("Request Time", ""),
                    "responseTime": r.get("Response Time", ""),
                    "openingBalance": r.get("Opening Balance", ""),
                    "closingBalance": r.get("Closing Balance", ""),
                    "comments": r.get("Comments", ""),
                    "srcAgentCode": r.get("Src Agent Code", ""),
                    "destAgentCode": r.get("Dest Agent Code", ""),
                } for r in rows
            ]
        })

    duplicate_transaction_count = sum(g["occurrences"] for g in groups)
    extra_duplicate_count = sum(g["occurrences"] - 1 for g in groups)

    return {
        "totalTransactions": len(transactions),
        "duplicateGroups": len(groups),
        "duplicateTransactionCount": duplicate_transaction_count,
        "extraDuplicateCount": extra_duplicate_count,
        "skippedTransactions": len(skipped_records),
        "duplicatesFound": len(groups) > 0,  # candidate matches only; AI determines likely duplicates
        "duplicateGroupsData": groups,
        "skippedRecords": skipped_records,
    }
