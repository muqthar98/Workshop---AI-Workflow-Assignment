# Duplicate Payment AI — FastAPI backend

This backend replaces the n8n workflow and keeps the React integration based on a multipart `FormData` upload to `POST /analyze`.

## 0. Multi-agent architecture

The pipeline is three agents chained by an orchestrator (`app/agents/orchestrator.py`):

1. **Detection Agent** (`app/agents/detection_agent.py`) — deterministic matching on `Comments`, `Src Agent Code`, `Dest Agent Code`, `Amount`. Flags candidates only; makes no judgment call.
2. **Analysis Agent** (`app/agents/analysis_agent.py`) — sends candidates to the LLM, classifies each as `LIKELY_DUPLICATE` / `NEEDS_REVIEW` / `NOT_DUPLICATE`. Degrades safely to `NEEDS_REVIEW` on any AI failure.
3. **Communication Agent** (`app/agents/communication_agent.py`) — routes notifications by audience instead of sending one generic email to one list:
   - **Finance team** — full report whenever there's anything to act on.
   - **Accounts Payable** — an action-oriented list of exactly which groups need manual verification (`NEEDS_REVIEW` only).
   - **Leadership** — escalated automatically only when the total value of `LIKELY_DUPLICATE` transactions crosses `LEADERSHIP_ESCALATION_THRESHOLD`.

   If you don't set the team-specific env vars below, this agent falls back to the original single-list behavior (`GMAIL_RECIPIENTS`), so existing `.env` files keep working with no changes.

   New `.env` options:
   ```
   GMAIL_RECIPIENTS_FINANCE=finance-team@example.com
   GMAIL_RECIPIENTS_AP=ap-team@example.com
   GMAIL_RECIPIENTS_LEADERSHIP=cfo@example.com
   LEADERSHIP_ESCALATION_THRESHOLD=100000
   ```

Each route sends independently — if one team's email fails, the others still go out, and `emailNotification.routes` in the API response reports success/failure per team.

## 1. Requirements

- Python 3.10+
- Ollama installed locally
- Gmail API OAuth Desktop credentials only if email notifications are enabled

## 2. Setup

From this directory:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and adjust values.

## 3. Start the local AI model

Install Ollama from https://ollama.com, then run:

```bash
ollama pull qwen2.5:7b
ollama serve
```

Keep Ollama running. The backend calls `http://localhost:11434/api/chat`.
For a machine with limited RAM, you can choose a smaller model such as `qwen2.5:3b` by changing `OLLAMA_MODEL` in `.env`.

## 4. Gmail API setup

1. Open Google Cloud Console: https://console.cloud.google.com/
2. Create/select a project and enable **Gmail API**.
3. Configure the OAuth consent screen for your project.
4. Create an OAuth Client ID with application type **Desktop app**.
5. Download the JSON file and place it in this backend folder as `credentials.json`.
6. In `.env`, set:
   - `GMAIL_ENABLED=true`
   - `GMAIL_SENDER=the-authorized-gmail-account@gmail.com`
   - `GMAIL_RECIPIENTS=finance-team@example.com`
   - `GMAIL_CREDENTIALS_FILE=credentials.json`
   - `GMAIL_TOKEN_FILE=token.json`
7. Start the backend. On first email send, a browser window opens for Gmail authorization. After consent, `token.json` is stored locally for subsequent sends.

The Gmail API uses the restricted `gmail.send` scope. Do not commit `credentials.json`, `token.json`, or `.env` to source control. For production deployments, use a secure OAuth/token storage strategy and an appropriate Google verification/consent setup.

## 5. Run FastAPI

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Health check: http://localhost:8000/health
- Interactive API docs: http://localhost:8000/docs
- Analyze endpoint: `POST http://localhost:8000/analyze`

## 6. React integration

Keep your existing `FormData` logic. Do not manually set the `Content-Type` header; the browser adds the multipart boundary.

```jsx
const formData = new FormData();
formData.append("file", file);
formData.append("analysisMode", analysisMode);
formData.append("fileName", file.name);

const response = await fetch("http://localhost:8000/analyze", {
  method: "POST",
  body: formData,
});

const result = await response.json();
if (!response.ok) {
  throw new Error(result.detail || "Analysis failed");
}
setAnalysisResult(result);
```

Set the backend URL in your frontend environment if preferred, e.g. `VITE_API_BASE_URL=http://localhost:8000`.

## 7. Matching and AI behavior

Candidate groups use exactly these four normalized fields:
- `Comments`
- `Src Agent Code`
- `Dest Agent Code`
- `Amount`

`Trans ID` is retained as an identifier only; it is never part of the matching key.

The AI classifications are:
- `LIKELY_DUPLICATE`
- `NEEDS_REVIEW`
- `NOT_DUPLICATE`

If Ollama is unreachable, times out, returns invalid JSON, or omits a candidate group, the backend conservatively marks the affected group `NEEDS_REVIEW`. Missing AI findings are never silently treated as clean.

`extraDuplicateCount` is the deterministic count of extra rows in candidate groups. It is not a count of confirmed duplicate payments. `duplicatesFound` means at least one group was classified `LIKELY_DUPLICATE`.

The status is:
- `duplicates_found` when one or more groups are `LIKELY_DUPLICATE`
- `needs_review` when no likely duplicates exist but at least one group needs review
- `no_duplicates` when all candidate groups are classified `NOT_DUPLICATE` or no candidate groups exist

The AI is advisory. Do not automate refunds or reversals based only on these classifications.

## 8. API response

The response preserves the dashboard fields:
`status`, `totalTransactions`, `duplicateGroupsDetected`, `duplicateGroupsAnalyzed`,
`likelyDuplicateGroups`, `reviewRequiredGroups`, `notDuplicateGroups`,
`likelyDuplicateTransactions`, `reviewRequiredTransactions`, `extraDuplicateCount`,
`skippedTransactions`, `duplicatesFound`, `findings`, and `finalRecommendation`.

It also includes `summary` and `emailNotification`.

## 9. Production notes

- Put the API behind HTTPS and authenticate finance users.
- Add audit logging, retention controls, and role-based access.
- Consider background jobs for large files/slow local models; the current endpoint waits for AI and email before returning.
- Do not expose Ollama directly to the public internet.
- Configure allowed CORS origins explicitly for your deployed frontend.
