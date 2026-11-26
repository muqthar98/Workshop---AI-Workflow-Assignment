# PayGuard AI — Duplicate Payment Monitor

Vite + React frontend for a finance-team duplicate-payment workflow.

## Run locally
```bash
npm install
npm run dev
```

## Configure n8n
Copy `.env.example` to `.env` and set:
```env
VITE_WORKFLOW_WEBHOOK_URL=http://localhost:5678/webhook/duplicate-payment-check
VITE_DEMO_MODE=true
```

Set `VITE_DEMO_MODE=false` when your n8n webhook is ready.

## Finance team upload and analysis modes
- **Manual start:** finance uploads a CSV/XLS/XLSX report, reviews the file status, then clicks **Start analysis**.
- **Automatic:** finance selects automatic mode; a valid file upload immediately triggers the analysis request.

The webhook receives a `scan_duplicates` action with filename, file size and transaction payload metadata. For production file processing, update the frontend/backend contract to upload the actual file as `multipart/form-data` or upload it to object storage and pass a secure file URL/reference to n8n. Do not rely on browser file metadata as file contents.

The email action uses `send_duplicate_payment_email`; configure the n8n workflow to send only after finance approval.
