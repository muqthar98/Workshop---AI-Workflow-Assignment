import React, { useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  Bell,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  Clock3,
  CreditCard,
  Download,
  FileSearch,
  Filter,
  Mail,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Wallet,
  X,
} from "lucide-react";

const initialTransactions = [
  {
    id: "TXN-90776",
    customer: "Sophia Chen",
    email: "s.chen@email.com",
    merchant: "Metro Travel",
    date: "Nov 23, 2026 · 04:16 PM",
    amount: 86.5,
    method: "Visa •••• 9012",
    reference: "BOOK-44102",
    status: "review",
    confidence: 76,
    pair: "TXN-90771",
    reason: "Same amount and customer; booking reference differs.",
  },
  {
    id: "TXN-90771",
    customer: "Sophia Chen",
    email: "s.chen@email.com",
    merchant: "Metro Travel",
    date: "Nov 23, 2026 · 04:11 PM",
    amount: 86.5,
    method: "Visa •••• 9012",
    reference: "BOOK-44098",
    status: "original",
    confidence: 76,
    pair: "TXN-90776",
    reason: "Potential match requires human review.",
  },
  {
    id: "TXN-90752",
    customer: "Noah Patel",
    email: "noah.p@email.com",
    merchant: "Bright Office Supplies",
    date: "Nov 23, 2026 · 01:22 PM",
    amount: 415.2,
    method: "Amex •••• 3004",
    reference: "PO-88210",
    status: "normal",
    confidence: 0,
    pair: "—",
    reason: "No matching transaction found.",
  },
];

const money = (n) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(
    n,
  );
const statusLabel = (s) =>
  ({
    duplicate: "Duplicate detected",
    original: "Original payment",
    review: "Needs review",
    normal: "No duplicate",
  })[s] || s;
const Badge = ({ status, children }) => (
  <span className={`badge ${status || ""}`}>
    <i />
    {children}
  </span>
);

export default function App() {
  const [transactions, setTransactions] = useState(initialTransactions);
  const [selected, setSelected] = useState(initialTransactions[0]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [emailOpen, setEmailOpen] = useState(false);
  const [emailTo, setEmailTo] = useState(initialTransactions[0].email);
  const [emailSubject, setEmailSubject] = useState(
    "Possible duplicate payment detected",
  );
  const [emailBody, setEmailBody] = useState(
    "Hello Olivia,\\n\\nOur payment monitoring system identified a possible duplicate charge for $1,299.00 (reference INV-2026-1842). Our team is reviewing this transaction. You do not need to make another payment.\\n\\nWe will share an update shortly.\\n\\nRegards,\\nPayments Support Team",
  );
  const [sentIds, setSentIds] = useState([]);
  const [analysisMode, setAnalysisMode] = useState("manual");
  const [uploadedFile, setUploadedFile] = useState(null);
  const [fileStatus, setFileStatus] = useState("idle");
  const [fileInputKey, setFileInputKey] = useState(0);
  const [analysisResult, setAnalysisResult] = useState(null);
  // const webhook = import.meta.env.VITE_WORKFLOW_WEBHOOK_URL;
  // const webhook =
  //   "http://localhost:5678/webhook-test/9f71c1c9-632f-4ebb-b53a-343e168666bd";

  const webhook = "http://localhost:8000/analyze"
  // const webhook = "http://localhost:5678/webhook/9f71c1c9-632f-4ebb-b53a-343e168666bd"
  const demoMode = import.meta.env.VITE_DEMO_MODE !== "false";

  // const duplicates = transactions.filter((t) => t.status === "duplicate");
  const reviewCount = transactions.filter((t) => t.status === "review").length;
  // const totalAtRisk = duplicates.reduce((sum, t) => sum + t.amount, 0);
  const visible = useMemo(
    () =>
      transactions.filter((t) => {
        const matches = [t.id, t.customer, t.merchant, t.reference]
          .join(" ")
          .toLowerCase()
          .includes(query.toLowerCase());
        const filterMatch =
          filter === "all" ||
          (filter === "flagged" &&
            ["duplicate", "review"].includes(t.status)) ||
          t.status === filter;
        return matches && filterMatch;
      }),
    [transactions, query, filter],
  );

  async function handleFileUpload(file) {
    if (!file) return;

    console.log("file::", file);

    console.log("fileName:", file.name);

    const allowed = /\.(csv|xlsx|xls)$/i.test(file.name);

    if (!allowed) {
      setNotice("Please upload a CSV or Excel file (.csv, .xlsx, .xls).");
      return;
    }

    setUploadedFile(file);
    setFileStatus("uploaded");

    setNotice(`File "${file.name}" uploaded locally and ready for analysis.`);

    if (analysisMode === "automatic") {
      await runScan(file);
    }
  }

  async function runScan(file) {
    try {
      if (!file) {
        setNotice("Please select a CSV file.");
        return;
      }

      setNotice("Uploading CSV and starting analysis...");

      // 1. Create FormData
      const formData = new FormData();

      formData.append("file", file);
      formData.append("analysisMode", analysisMode);
      formData.append("fileName", file.name);

      // 2. Debug FormData
      console.log("FormData contents:");

      for (const [key, value] of formData.entries()) {
        console.log(
          key,
          value instanceof File
            ? {
                name: value.name,
                size: value.size,
                type: value.type,
              }
            : value,
        );
      }

      // 3. Send CSV to n8n initial Webhook
      const response = await fetch(webhook, {
        method: "POST",
        body: formData,
      });

      // 4. Check HTTP response
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Webhook failed: ${response.status} - ${errorText}`);
      }

      // 5. Receive final response from n8n
      const result = await response.json();

      console.log("Final n8n Analysis Response:", result);

      // 6. Store analysis result in React state
      setAnalysisResult(result);

      // 7. Update UI based on analysis status
      switch (result.status) {
        case "duplicates_found":
          setNotice("Potential duplicate payments detected.");
          break;

        case "needs_review":
          setNotice("Analysis completed. Manual review required.");
          break;

        case "no_duplicates":
          setNotice("Analysis completed. No likely duplicates found.");
          break;

        default:
          setNotice("Analysis completed. Please review the report.");
      }
    } catch (error) {
      console.error("Payment analysis error:", error);
      setNotice(error.message || "Failed to process CSV. Please try again.");
    }
  }

  function exportCsv() {
    const rows = [
      [
        "Transaction ID",
        "Customer",
        "Email",
        "Merchant",
        "Date",
        "Amount",
        "Reference",
        "Status",
        "Confidence",
      ],
      ...visible.map((t) => [
        t.id,
        t.customer,
        t.email,
        t.merchant,
        t.date,
        t.amount,
        t.reference,
        t.status,
        t.confidence,
      ]),
    ];
    const csv = rows
      .map((r) =>
        r.map((v) => `"${String(v).replaceAll('"', '""')}"`).join(","),
      )
      .join("\\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "payment-transactions.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <ShieldCheck size={21} />
          </div>
          <span>
            payguard<span className="brand-ai">.ai</span>
          </span>
        </div>
        <div className="workspace">
          <div className="workspace-icon">AC</div>
          <div>
            <b>Acme Corporation</b>
            <small>Payments workspace</small>
          </div>
          <ChevronDown size={15} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          <a className="active">
            <Activity size={17} /> Overview
          </a>
          <a onClick={() => setFilter("all")}>
            <CreditCard size={17} /> Transactions
          </a>
          {/* <a onClick={() => setFilter("flagged")}>
            <AlertCircle size={17} /> Duplicate alerts{" "}
            <span className="nav-count">{duplicates.length + reviewCount}</span>
          </a> */}
          <a onClick={() => setEmailOpen(true)}>
            <Mail size={17} /> Email activity
          </a>
        </nav>
        <div className="nav-label tools-label">AUTOMATION</div>
        <nav>
          <a onClick={runScan}>
            <Sparkles size={17} /> AI detection workflow
          </a>
          <a>
            <FileSearch size={17} /> Audit logs
          </a>
        </nav>
        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-icon">
              <CircleHelp size={17} />
            </div>
            <b>Need a hand?</b>
            <p>Learn how PayGuard AI detects duplicate payments.</p>
            <a>
              View documentation <span>↗</span>
            </a>
          </div>
          <div className="profile">
            <div className="avatar">JD</div>
            <div>
              <b>Jordan Davis</b>
              <small>Finance Admin</small>
            </div>
            <MoreHorizontal size={18} />
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> <b>Overview</b>
          </div>
          <div className="top-actions">
            <div className="live-status">
              <i /> System operational
            </div>
            <button className="icon-btn" aria-label="Notifications">
              <Bell size={18} />
              <em />
            </button>
            <div className="top-avatar">JD</div>
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                <span className="eyebrow-dot" /> PAYMENT INTELLIGENCE
              </div>
              <h1>
                Good morning, Jordan <span>✦</span>
              </h1>
              <p>Here’s what’s happening with your payments today.</p>
            </div>
            <button className="primary-btn" onClick={runScan} disabled={busy}>
              <Sparkles size={16} />
              {busy ? "Processing…" : "Run AI detection"}
              <span className="btn-shortcut">⌘ ↵</span>
            </button>
          </div>
          {notice && (
            <div className="notice">
              <CheckCircle2 size={17} />
              <span>{notice}</span>
              <button onClick={() => setNotice("")}>
                <X size={16} />
              </button>
            </div>
          )}

          <section className="stats-grid">
            <Stat
              title="Total transactions"
              value={(
                analysisResult?.totalTransactions ?? transactions.length
              ).toLocaleString()}
              change={analysisResult ? "Latest analysis" : "Today"}
              icon={<Wallet size={18} />}
              tone="blue"
              foot="Across all payment sources"
            />

            <Stat
              title="Candidate duplicate groups"
              value={(analysisResult?.duplicateGroupsDetected ?? 0).toString()}
              change="Initial matching"
              icon={<AlertCircle size={18} />}
              tone="red"
              foot="Groups identified by matching transaction fields"
            />

            <Stat
              title="Likely duplicates"
              value={(analysisResult?.likelyDuplicateGroups ?? 0).toString()}
              change="AI classification"
              icon={<ShieldCheck size={18} />}
              tone="amber"
              foot="Groups classified as likely duplicates"
            />

            <Stat
              title="Awaiting review"
              value={(
                analysisResult?.reviewRequiredGroups ?? reviewCount
              ).toString()}
              change="Review queue"
              icon={<Clock3 size={18} />}
              tone="purple"
              foot="Groups requiring human verification"
            />
          </section>

          <section className="workflow-card">
            <div className="workflow-top">
              <div>
                <div className="section-kicker">
                  <Sparkles size={14} /> AUTOMATED WORKFLOW
                </div>
                <h2>Duplicate payment detection</h2>
                <p>
                  AI analyzes payment records, flags suspicious matches and
                  prepares customer notifications.
                </p>
              </div>
              <Badge status="running">Workflow active</Badge>
            </div>
            <div className="workflow-steps">
              <WorkflowStep
                number="01"
                icon={<CreditCard size={17} />}
                title="Payment received"
                desc="Import transactions"
                state="done"
              />
              <div className="step-line done" />
              <WorkflowStep
                number="02"
                icon={<Sparkles size={17} />}
                title="AI duplicate check"
                desc="Compare payment signals"
                state="done"
              />
              <div className="step-line done" />
              <WorkflowStep
                number="03"
                icon={<ShieldCheck size={17} />}
                title="Review & classify"
                desc="Flag likely duplicates"
                state="done"
              />
              <div className="step-line" />
              <WorkflowStep
                number="04"
                icon={<Send size={17} />}
                title="Email notification"
                desc="Notify customer"
                state="pending"
              />
            </div>
            <div className="workflow-footer">
              <span>
                <span className="pulse" /> Last scan: Today, 10:45 AM
              </span>
              <button className="text-btn" onClick={runScan}>
                Run workflow <ArrowUpRight size={15} />
              </button>
            </div>
          </section>

          <section className="upload-card">
            <div className="upload-heading">
              <div>
                <div className="section-kicker">
                  <FileSearch size={14} /> FINANCE TEAM SUBMISSION
                </div>
                <h2>Upload payment report</h2>
                <p>
                  Submit the finance team's payment export to start duplicate
                  detection.
                </p>
              </div>
              <Badge
                status={
                  fileStatus === "analyzed"
                    ? "running"
                    : fileStatus === "uploaded"
                      ? "review"
                      : "normal"
                }
              >
                {fileStatus === "analyzed"
                  ? "Analysis completed"
                  : fileStatus === "uploaded"
                    ? "File ready"
                    : "Waiting for file"}
              </Badge>
            </div>
            <div className="upload-controls">
              <label className="upload-drop">
                <input
                  key={fileInputKey}
                  type="file"
                  accept=".csv,.xlsx,.xls,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel"
                  onChange={(e) => handleFileUpload(e.target.files?.[0])}
                />
                <span className="upload-icon">
                  <FileSearch size={20} />
                </span>
                <b>
                  {uploadedFile ? uploadedFile.name : "Choose a payment report"}
                </b>
                <small>
                  {uploadedFile
                    ? `${(uploadedFile.size / 1024).toFixed(1)} KB · Ready to analyze`
                    : "Drag a file here or browse · CSV, XLSX, XLS"}
                </small>
              </label>
              <div className="upload-mode">
                <span className="mode-label">WHEN SHOULD ANALYSIS START?</span>
                <div className="mode-options">
                  <button
                    className={
                      analysisMode === "automatic"
                        ? "mode-option active"
                        : "mode-option"
                    }
                    onClick={() => setAnalysisMode("automatic")}
                  >
                    <span className="mode-radio" />
                    <span>
                      <b>Automatic</b>
                      <small>Analyze immediately after upload</small>
                    </span>
                  </button>
                </div>
                <button
                  className="primary-btn start-analysis"
                  onClick={() => runScan()}
                  disabled={
                    busy || !uploadedFile || analysisMode === "automatic"
                  }
                >
                  <Sparkles size={15} />
                  {busy ? "Analyzing…" : "Start analysis"}
                </button>
                {analysisMode === "automatic" && (
                  <small className="auto-hint">
                    Automatic mode is enabled. Uploading a valid file starts the
                    analysis.
                  </small>
                )}
              </div>
            </div>
            {uploadedFile && (
              <div className="file-actions">
                <span>
                  <CheckCircle2 size={14} />{" "}
                  {fileStatus === "analyzed"
                    ? "Report analyzed"
                    : "Report uploaded and awaiting analysis"}
                </span>
                <button
                  className="text-btn"
                  onClick={() => {
                    setUploadedFile(null);
                    setFileStatus("idle");
                    setFileInputKey((k) => k + 1);
                  }}
                >
                  Remove file <X size={13} />
                </button>
              </div>
            )}
          </section>

          {analysisResult && (
            <section className="table-card analysis-report">
              <div className="table-heading">
                <div>
                  <div className="section-kicker">
                    <Sparkles size={14} /> AI ANALYSIS REPORT
                  </div>
                  <h2>Duplicate payment investigation</h2>
                  <p>
                    Analysis results generated from your uploaded finance
                    report.
                  </p>
                </div>

                <Badge
                  status={
                    analysisResult.status === "duplicates_found"
                      ? "duplicate"
                      : analysisResult.status === "needs_review"
                        ? "review"
                        : "normal"
                  }
                >
                  {analysisResult.status?.replaceAll("_", " ")}
                </Badge>
              </div>

              <div className="analysis-summary">
                <div>
                  <small>Groups analyzed</small>
                  <h3>{analysisResult.duplicateGroupsAnalyzed ?? 0}</h3>
                </div>

                <div>
                  <small>Not duplicates</small>
                  <h3>{analysisResult.notDuplicateGroups ?? 0}</h3>
                </div>

                <div>
                  <small>Transactions for review</small>
                  <h3>{analysisResult.reviewRequiredTransactions ?? 0}</h3>
                </div>

                <div>
                  <small>Extra candidate transactions</small>
                  <h3>{analysisResult.extraDuplicateCount ?? 0}</h3>
                </div>
              </div>

              <div className="ai-insight">
                <div className="insight-title">
                  <span>
                    <Sparkles size={15} /> AI RECOMMENDATION
                  </span>
                </div>

                <p>
                  {analysisResult.finalRecommendation ||
                    "No recommendation was returned."}
                </p>
              </div>

              {analysisResult.findings?.length > 0 && (
                <div className="findings-list">
                  <h3>AI findings</h3>

                  {analysisResult.findings.map((finding, index) => (
                    <div className="finding-item" key={index}>
                      <div>
                        <b>Candidate Group {index + 1}</b>

                        <Badge
                          status={
                            finding.classification === "LIKELY_DUPLICATE"
                              ? "duplicate"
                              : finding.classification === "NEEDS_REVIEW"
                                ? "review"
                                : "normal"
                          }
                        >
                          {finding.classification?.replaceAll("_", " ")}
                        </Badge>
                      </div>

                      <p>{finding.reason}</p>

                      <small>
                        Transaction IDs:{" "}
                        {finding.transactionIds?.join(", ") || "Not provided"}
                      </small>

                      {finding.recommendation && (
                        <p>
                          <b>Recommendation:</b> {finding.recommendation}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          <section className="table-card">
            <div className="table-heading">
              <div>
                <h2>Recent transactions</h2>
                <p>Monitor and investigate payment activity</p>
              </div>
              <div className="table-actions">
                <button className="secondary-btn" onClick={exportCsv}>
                  <Download size={15} /> Export
                </button>
                <button
                  className="secondary-btn"
                  onClick={() => {
                    setQuery("");
                    setFilter("all");
                  }}
                >
                  <Filter size={15} /> Filters
                </button>
              </div>
            </div>
            <div className="table-toolbar">
              <div className="search-box">
                <Search size={16} />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search transactions, customers…"
                />
              </div>
              <div className="filter-tabs">
                {[
                  ["all", "All"],
                  ["flagged", "Flagged"],
                  ["duplicate", "Duplicates"],
                  ["review", "Review"],
                ].map(([v, l]) => (
                  <button
                    key={v}
                    className={filter === v ? "selected" : ""}
                    onClick={() => setFilter(v)}
                  >
                    {l}
                  </button>
                ))}
              </div>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>TRANSACTION</th>
                    <th>CUSTOMER</th>
                    <th>DATE</th>
                    <th>AMOUNT</th>
                    <th>AI RESULT</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((t) => (
                    <tr
                      key={t.id}
                      className={selected.id === t.id ? "row-selected" : ""}
                      onClick={() => setSelected(t)}
                    >
                      <td>
                        <b className="txn-id">{t.id}</b>
                        <small>{t.reference}</small>
                      </td>
                      <td>
                        <div className="customer-cell">
                          <div className="mini-avatar">
                            {t.customer
                              .split(" ")
                              .map((x) => x[0])
                              .join("")}
                          </div>
                          <div>
                            <b>{t.customer}</b>
                            <small>{t.email}</small>
                          </div>
                        </div>
                      </td>
                      <td className="date-cell">{t.date}</td>
                      <td className="amount-cell">{money(t.amount)}</td>
                      <td>
                        <Badge status={t.status}>{statusLabel(t.status)}</Badge>
                      </td>
                      <td>
                        <button
                          className="dots"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelected(t);
                          }}
                        >
                          <MoreHorizontal size={18} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {visible.length === 0 && (
                <div className="empty">No transactions match your search.</div>
              )}
            </div>
            <div className="table-bottom">
              <span>
                Showing <b>{visible.length}</b> of <b>{transactions.length}</b>{" "}
                transactions
              </span>
              <span>
                Updated just now <RefreshCw size={12} />
              </span>
            </div>
          </section>
          <footer>
            © 2026 PayGuard AI{" "}
            <span>Secure payment monitoring · Powered by AI</span>
          </footer>
        </div>
      </main>

      <aside className="detail-panel">
        <div className="detail-header">
          <div>
            <span className="panel-kicker">TRANSACTION INSIGHT</span>
            <h3>Investigation</h3>
          </div>
          <button className="icon-btn">
            <MoreHorizontal size={19} />
          </button>
        </div>
        <div className="selected-amount">
          <div className="amount-icon">
            <CreditCard size={20} />
          </div>
          <div>
            <small>Selected transaction</small>
            <h2>{money(selected.amount)}</h2>
            <span>{selected.id}</span>
          </div>
        </div>
        <div className="detail-status">
          <Badge status={selected.status}>{statusLabel(selected.status)}</Badge>
          <span className="confidence">
            {selected.confidence
              ? `${selected.confidence}% confidence`
              : "No match"}
          </span>
        </div>
        <div className="detail-section">
          <h4>PAYMENT DETAILS</h4>
          <Detail label="Customer" value={selected.customer} />
          <Detail label="Email" value={selected.email} />
          <Detail label="Merchant" value={selected.merchant} />
          <Detail label="Payment method" value={selected.method} />
          <Detail label="Reference" value={selected.reference} />
          <Detail label="Date" value={selected.date} />
        </div>
        <div className="ai-insight">
          <div className="insight-title">
            <span>
              <Sparkles size={15} /> AI ANALYSIS
            </span>
            <span className="confidence-pill">
              {selected.confidence || "—"}%
            </span>
          </div>
          <p>{selected.reason}</p>
          {selected.pair !== "—" && (
            <div className="matched-record">
              <div>
                <small>MATCHED TRANSACTION</small>
                <b>{selected.pair}</b>
              </div>
              <ArrowUpRight size={15} />
            </div>
          )}
        </div>
        <div className="detail-actions">
          <button
            className="primary-btn full"
            onClick={() => {
              setEmailTo(selected.email);
              setEmailOpen(true);
            }}
            disabled={!["duplicate", "review"].includes(selected.status)}
          >
            <Mail size={16} />
            {sentIds.includes(selected.id)
              ? "Send another email"
              : "Prepare customer email"}
          </button>
          <button
            className="secondary-btn full"
            onClick={() => {
              setTransactions((ts) =>
                ts.map((t) =>
                  t.id === selected.id ? { ...t, status: "normal" } : t,
                ),
              );
              setNotice(`${selected.id} marked as reviewed.`);
            }}
          >
            <Check size={16} /> Mark as reviewed
          </button>
        </div>
        <div className="sent-note">
          <ShieldCheck size={15} />
          <span>
            Emails are sent only after an authorized user triggers the action.
          </span>
        </div>
      </aside>

      {emailOpen && (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setEmailOpen(false);
          }}
        >
          <div className="email-modal">
            <div className="modal-head">
              <div>
                <span className="panel-kicker">CUSTOMER COMMUNICATION</span>
                <h2>Send payment notification</h2>
              </div>
              <button className="icon-btn" onClick={() => setEmailOpen(false)}>
                <X size={19} />
              </button>
            </div>
            <div className="email-context">
              <Sparkles size={16} />
              <span>
                AI identified a possible duplicate for{" "}
                <b>{selected.customer}</b> · {money(selected.amount)}
              </span>
            </div>
            <label>
              TO
              <input
                value={emailTo}
                onChange={(e) => setEmailTo(e.target.value)}
                type="email"
              />
            </label>
            <label>
              SUBJECT
              <input
                value={emailSubject}
                onChange={(e) => setEmailSubject(e.target.value)}
              />
            </label>
            <label>
              MESSAGE
              <textarea
                rows="8"
                value={emailBody}
                onChange={(e) => setEmailBody(e.target.value)}
              />
            </label>
            <div className="modal-footer">
              <span>
                <ShieldCheck size={14} /> Review before sending
              </span>
              <div>
                <button
                  className="secondary-btn"
                  onClick={() => setEmailOpen(false)}
                >
                  Cancel
                </button>
                <button
                  className="primary-btn"
                  onClick={sendEmail}
                  disabled={busy || !emailTo.includes("@")}
                >
                  <Send size={15} />
                  {busy ? "Sending…" : "Send email"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ title, value, change, icon, tone, foot }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{title}</span>
        <div className={`stat-icon ${tone}`}>{icon}</div>
      </div>
      <div className="stat-value">{value}</div>
      <div className="stat-foot">
        <span className={`stat-change ${tone}`}>{change}</span>
        <span>{foot}</span>
      </div>
    </div>
  );
}
function WorkflowStep({ number, icon, title, desc, state }) {
  return (
    <div className="workflow-step">
      <div className={`step-icon ${state}`}>
        {state === "done" ? <Check size={16} /> : icon}
      </div>
      <div>
        <small>{number}</small>
        <b>{title}</b>
        <span>{desc}</span>
      </div>
    </div>
  );
}
function Detail({ label, value }) {
  return (
    <div className="detail-row">
      <span>{label}</span>
      <b>{value}</b>
    </div>
  );
}
