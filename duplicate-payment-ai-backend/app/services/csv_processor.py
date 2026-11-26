import io
import re
import pandas as pd

REQUIRED_COLUMNS = [
    "Trans ID", "Trans Type", "Src Agent Code", "Agent Type",
    "Dest Agent Code", "Amount", "Opening Balance", "Closing Balance",
    "Result Description", "Comments", "Request Time", "Response Time",
]

def _header_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).strip().lower())

HEADER_LOOKUP = {_header_key(c): c for c in REQUIRED_COLUMNS}

def read_transactions(file_bytes: bytes) -> tuple[list[dict], list[str]]:
    try:
        df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Could not read CSV: {exc}") from exc

    renamed = {}
    for col in df.columns:
        canonical = HEADER_LOOKUP.get(_header_key(col))
        if canonical:
            renamed[col] = canonical
    df = df.rename(columns=renamed)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError("CSV is missing required columns: " + ", ".join(missing))

    df = df[REQUIRED_COLUMNS].fillna("")
    records = []
    for row in df.to_dict(orient="records"):
        records.append({k: str(v).strip() for k, v in row.items()})
    return records, []
