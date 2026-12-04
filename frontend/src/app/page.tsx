"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bot,
  CheckCircle2,
  Clock,
  FileText,
  Layers,
  Lock,
  MessageSquare,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  User,
  UserCheck,
  XCircle,
} from "lucide-react";

const API_BASE = "http://localhost:8000";

interface DemoScenario {
  label: string;
  description: string;
  transaction_id: string;
  user_id: string;
  amount: number;
  currency: string;
  status: string;
  prompt: string;
}

const FALLBACK_SCENARIOS: DemoScenario[] = [
  {
    label: "Auto-Refund (< KES 5k)",
    description: "Small FAILED_TIMEOUT within 7 days",
    transaction_id: "TXN-8801",
    user_id: "usr-001-wanjiku",
    amount: 1250,
    currency: "KES",
    status: "FAILED_TIMEOUT",
    prompt: "Please help me with a refund for transaction TXN-8801 (KES 1,250.00 at Naivas Supermarket).",
  },
  {
    label: "HITL Approval (>= KES 5k)",
    description: "High-value FAILED_TIMEOUT requiring supervisor",
    transaction_id: "TXN-8806",
    user_id: "usr-002-omondi",
    amount: 12500,
    currency: "KES",
    status: "FAILED_TIMEOUT",
    prompt: "Please help me with a refund for transaction TXN-8806 (KES 12,500.00 at Carrefour Two Rivers).",
  },
  {
    label: "Completed Dispute",
    description: "COMPLETED merchant payment dispute",
    transaction_id: "TXN-8810",
    user_id: "usr-001-wanjiku",
    amount: 2100,
    currency: "KES",
    status: "COMPLETED",
    prompt: "I want to dispute transaction TXN-8810 (KES 2,100.00 at Java House Kimathi).",
  },
  {
    label: "Expired Claim (> 14d)",
    description: "Ineligible per 7-day refund policy",
    transaction_id: "TXN-8814",
    user_id: "usr-001-wanjiku",
    amount: 1800,
    currency: "KES",
    status: "FAILED_TIMEOUT",
    prompt: "Please refund transaction TXN-8814 (KES 1,800.00 at TotalEnergies Karen).",
  },
];

interface TraceStep {
  node: string;
  status: "running" | "done" | "paused";
  intent?: string | null;
  decision?: string | null;
  decision_reason?: string | null;
  timestamp: string;
}

interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

interface ApprovalItem {
  ticket_id: string;
  thread_id: string;
  user_id: string;
  user_name: string;
  kyc_tier: string;
  account_status: string;
  transaction_id: string | null;
  amount: number | null;
  currency: string;
  txn_status: string | null;
  txn_age_days: number | null;
  ai_decision: string | null;
  policy_reason: string | null;
  created_at: string;
}

interface AuditLogItem {
  id: string;
  thread_id: string;
  agent_node: string;
  action_taken: string;
  payload: Record<string, unknown>;
  approved_by: string | null;
  created_at: string;
}

const PIPELINE_NODES = [
  { id: "triage", label: "Triage & Guardrails", sub: "gemini-2.5-flash • PII & Injection" },
  { id: "context_gatherer", label: "DB & Policy RAG", sub: "SQLAlchemy + pgvector" },
  { id: "policy_evaluator", label: "Policy Evaluator", sub: "gemini-2.5-pro • SOP Compliance" },
  { id: "action_executor", label: "Action / HITL Gate", sub: "interrupt_before • Hard Cap" },
  { id: "responder", label: "Customer Responder", sub: "Policy-Cited Resolution" },
];

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<"portal" | "console" | "audit">("portal");
  const [scenarios, setScenarios] = useState<DemoScenario[]>(FALLBACK_SCENARIOS);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [threadId, setThreadId] = useState(() => `thread-${Date.now()}`);
  const [isStreaming, setIsStreaming] = useState(false);
  const [traceSteps, setTraceSteps] = useState<Record<string, TraceStep>>({});

  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loadingConsole, setLoadingConsole] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/api/demo-scenarios`)
      .then((r) => {
        if (!r.ok) throw new Error("Offline");
        setBackendOnline(true);
        return r.json();
      })
      .then((data) => Array.isArray(data) && data.length > 0 && setScenarios(data))
      .catch(() => setBackendOnline(false));
    fetchConsoleData();
  }, []);

  const fetchConsoleData = async () => {
    setLoadingConsole(true);
    try {
      const [appRes, logRes] = await Promise.all([
        fetch(`${API_BASE}/api/approvals`),
        fetch(`${API_BASE}/api/audit-logs`),
      ]);
      if (appRes.ok) {
        setApprovals(await appRes.json());
        setBackendOnline(true);
      }
      if (logRes.ok) setAuditLogs(await logRes.json());
    } catch {
      setBackendOnline(false);
    } finally {
      setLoadingConsole(false);
    }
  };

  useEffect(() => {
    if (activeTab === "console" || activeTab === "audit") {
      fetchConsoleData();
    }
  }, [activeTab]);

  const sendMessage = async (textToSend?: string) => {
    const content = (textToSend ?? input).trim();
    if (!content || isStreaming) return;

    const currentThread = `thread-${Date.now()}`;
    setThreadId(currentThread);
    setMessages((prev) => [...prev, { role: "user", content }]);
    if (!textToSend) setInput("");
    setTraceSteps({});
    setIsStreaming(true);

    try {
      const res = await fetch(`${API_BASE}/api/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ thread_id: currentThread, message: content }),
      });

      if (!res.body) throw new Error("No response stream");
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const part of parts) {
          const eventMatch = part.match(/^event:\s*(.+)$/m);
          const dataMatch = part.match(/^data:\s*(.+)$/m);
          if (!eventMatch || !dataMatch) continue;

          const eventType = eventMatch[1].trim();
          const payload = JSON.parse(dataMatch[1]);

          if (eventType === "node_update") {
            setTraceSteps((prev) => ({
              ...prev,
              [payload.node]: {
                node: payload.node,
                status: "done",
                intent: payload.intent,
                decision: payload.decision,
                decision_reason: payload.decision_reason,
                timestamp: new Date().toLocaleTimeString(),
              },
            }));
          } else if (eventType === "hitl_paused") {
            setTraceSteps((prev) => ({
              ...prev,
              action_executor: {
                node: "action_executor",
                status: "paused",
                decision: payload.decision,
                decision_reason: payload.decision_reason,
                timestamp: new Date().toLocaleTimeString(),
              },
            }));
            setMessages((prev) => [
              ...prev,
              {
                role: "system",
                content: `Execution paused at HITL Approval Gate (${payload.thread_id}).\nReason: ${payload.decision_reason}`,
              },
            ]);
            fetchConsoleData();
          } else if (eventType === "final_message") {
            setMessages((prev) => [...prev, { role: "assistant", content: payload.content }]);
            fetchConsoleData();
          }
        }
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: "system",
          content: "Backend API is unreachable at http://localhost:8000. Start the FastAPI server to run live agent evaluations.",
        },
      ]);
    } finally {
      setIsStreaming(false);
    }
  };

  const handleDecision = async (tId: string, approved: boolean) => {
    await fetch(`${API_BASE}/api/approvals/${tId}/decide`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        approved,
        supervisor_name: "SUPERVISOR_001",
        notes: approved ? "Verified & approved in Ops Console" : "Rejected in Ops Console",
      }),
    });
    await fetchConsoleData();
  };

  const totalKesPending = approvals.reduce((acc, item) => acc + (item.amount || 0), 0);

  return (
    <div className="h-screen flex bg-[#fafafa] text-zinc-950 overflow-hidden">
      {/* Left Sidebar (micro1-style clean white) */}
      <aside className="hidden md:flex w-64 flex-col border-r border-zinc-200 bg-white shrink-0">
        <div className="h-16 px-5 border-b border-zinc-200 flex items-center gap-3">
          <div className="h-8 w-8 rounded-lg bg-zinc-950 flex items-center justify-center">
            <ShieldCheck className="h-4 w-4 text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-zinc-950">SteweyAI</div>
            <div className="text-[11px] text-zinc-500">KES Ops Platform</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          <button
            onClick={() => setActiveTab("portal")}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
              activeTab === "portal"
                ? "bg-zinc-100 text-zinc-950"
                : "text-zinc-600 hover:text-zinc-950 hover:bg-zinc-50"
            }`}
          >
            <MessageSquare className="h-4 w-4 text-indigo-600" />
            Support Portal
          </button>

          <button
            onClick={() => setActiveTab("console")}
            className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition ${
              activeTab === "console"
                ? "bg-zinc-100 text-zinc-950"
                : "text-zinc-600 hover:text-zinc-950 hover:bg-zinc-50"
            }`}
          >
            <span className="flex items-center gap-3">
              <UserCheck className="h-4 w-4 text-amber-600" />
              Supervisor Queue
            </span>
            {approvals.length > 0 && (
              <span className="px-2 py-0.5 text-[11px] rounded-full bg-amber-100 text-amber-800 font-semibold">
                {approvals.length}
              </span>
            )}
          </button>

          <button
            onClick={() => setActiveTab("audit")}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
              activeTab === "audit"
                ? "bg-zinc-100 text-zinc-950"
                : "text-zinc-600 hover:text-zinc-950 hover:bg-zinc-50"
            }`}
          >
            <FileText className="h-4 w-4 text-emerald-600" />
            Audit &amp; Compliance
          </button>
        </nav>

        <div className="p-4 border-t border-zinc-200 space-y-2.5 bg-zinc-50/60">
          <div className="text-[11px] uppercase tracking-wider text-zinc-400 font-semibold">
            Infrastructure
          </div>
          <div className="flex items-center justify-between text-xs text-zinc-600">
            <span className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${
                  backendOnline ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              FastAPI + LangGraph
            </span>
            <span className="text-[11px] font-mono text-zinc-400">:8000</span>
          </div>
          <div className="flex items-center justify-between text-xs text-zinc-600">
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-indigo-500" />
              Arize Phoenix
            </span>
            <span className="text-[11px] font-mono text-zinc-400">:6006</span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 h-screen">
        {/* Top Header */}
        <header className="h-16 border-b border-zinc-200 bg-white px-6 flex items-center justify-between shrink-0">
          <div>
            <h1 className="text-base font-semibold text-zinc-950 tracking-tight">
              {activeTab === "portal"
                ? "Customer Support Portal"
                : activeTab === "console"
                ? "Ops Supervisor Console"
                : "Compliance & Audit Trail"}
            </h1>
            <p className="text-xs text-zinc-500">
              {activeTab === "portal"
                ? "Real-time multi-agent triage, policy RAG, and automated KES refund execution"
                : activeTab === "console"
                ? "Human-in-the-Loop (HITL) review queue for high-value and disputed transactions"
                : "Immutable record of all automated, supervisor-approved, and guardrail-blocked actions"}
            </p>
          </div>

          <div className="flex items-center gap-2.5">
            <span
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
                backendOnline
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-amber-50 text-amber-700 border-amber-200"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  backendOnline ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              {backendOnline ? "API Connected" : "API Offline"}
            </span>
            <span className="hidden lg:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-zinc-100 border border-zinc-200 text-xs font-mono text-zinc-600">
              <Lock className="h-3 w-3 text-zinc-500" />
              {threadId}
            </span>
            <button
              onClick={fetchConsoleData}
              className="p-2 rounded-lg bg-white hover:bg-zinc-50 border border-zinc-200 text-zinc-600 transition"
              title="Refresh data"
            >
              <RefreshCw className={`h-4 w-4 ${loadingConsole ? "animate-spin" : ""}`} />
            </button>
          </div>
        </header>

        {/* View 1: Customer Support Portal */}
        {activeTab === "portal" && (
          <main className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 gap-5 p-5 max-w-[1440px] w-full mx-auto">
            {/* Chat Column */}
            <section className="lg:col-span-7 flex flex-col min-h-0 bg-white border border-zinc-200 rounded-2xl shadow-sm overflow-hidden">
              {/* Quick Test Scenarios */}
              <div className="p-4 border-b border-zinc-200 bg-zinc-50/70 shrink-0">
                <div className="flex items-center gap-1.5 text-xs font-medium text-zinc-500 mb-2.5">
                  <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                  Quick Test Scenarios
                </div>
                <div className="flex flex-wrap gap-2">
                  {scenarios.map((s) => (
                    <button
                      key={s.transaction_id}
                      onClick={() => setInput(s.prompt)}
                      className="text-xs px-3 py-1.5 rounded-full bg-white hover:bg-indigo-50 border border-zinc-200 hover:border-indigo-300 text-zinc-800 transition flex items-center gap-1.5 shadow-2xs"
                      title={s.description}
                    >
                      <span className="font-medium">{s.label}</span>
                      <span className="text-[11px] font-mono text-zinc-400">{s.transaction_id}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Messages (scrolls cleanly, input pinned at bottom) */}
              <div className="flex-1 min-h-0 p-5 space-y-4 overflow-y-auto">
                {messages.length === 0 && (
                  <div className="h-full flex flex-col items-center justify-center text-zinc-500 text-sm text-center">
                    <div className="h-12 w-12 rounded-2xl bg-zinc-100 border border-zinc-200 flex items-center justify-center mb-3">
                      <Bot className="h-6 w-6 text-indigo-600" />
                    </div>
                    <p className="text-zinc-900 font-medium">Ready to assist</p>
                    <p className="text-xs text-zinc-500 mt-1 max-w-sm">
                      Select a Quick Test Scenario above or type a customer inquiry with a transaction ID.
                    </p>
                  </div>
                )}

                {messages.map((m, idx) => (
                  <div
                    key={idx}
                    className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    {m.role !== "user" && (
                      <div className="h-8 w-8 rounded-full bg-zinc-100 border border-zinc-200 flex items-center justify-center shrink-0 mt-0.5">
                        {m.role === "system" ? (
                          <AlertTriangle className="h-4 w-4 text-amber-600" />
                        ) : (
                          <Bot className="h-4 w-4 text-indigo-600" />
                        )}
                      </div>
                    )}
                    <div
                      className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                        m.role === "user"
                          ? "bg-zinc-950 text-white"
                          : m.role === "system"
                          ? "bg-amber-50 border border-amber-200 text-amber-900"
                          : "bg-zinc-100 border border-zinc-200 text-zinc-900"
                      }`}
                    >
                      {m.content}
                      {m.role === "system" && m.content.includes("HITL") && (
                        <button
                          onClick={() => setActiveTab("console")}
                          className="mt-2.5 inline-flex items-center gap-1 text-xs font-semibold text-amber-800 hover:text-amber-950 underline underline-offset-4"
                        >
                          Open Supervisor Queue <ArrowUpRight className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                    {m.role === "user" && (
                      <div className="h-8 w-8 rounded-full bg-zinc-950 flex items-center justify-center shrink-0 mt-0.5">
                        <User className="h-4 w-4 text-white" />
                      </div>
                    )}
                  </div>
                ))}

                {isStreaming && (
                  <div className="flex gap-3 justify-start">
                    <div className="h-8 w-8 rounded-full bg-zinc-100 border border-zinc-200 flex items-center justify-center shrink-0">
                      <Bot className="h-4 w-4 text-indigo-600 animate-pulse" />
                    </div>
                    <div className="rounded-2xl px-4 py-3 text-xs text-zinc-600 bg-zinc-100 border border-zinc-200 flex items-center gap-2">
                      <span className="h-1.5 w-1.5 rounded-full bg-indigo-600 animate-bounce" />
                      <span className="h-1.5 w-1.5 rounded-full bg-indigo-600 animate-bounce [animation-delay:150ms]" />
                      <span className="h-1.5 w-1.5 rounded-full bg-indigo-600 animate-bounce [animation-delay:300ms]" />
                      <span className="ml-1">Agents evaluating policy &amp; transaction...</span>
                    </div>
                  </div>
                )}
              </div>

              {/* Pinned Input Bar */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  sendMessage();
                }}
                className="p-4 border-t border-zinc-200 bg-white flex gap-2.5 shrink-0"
              >
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Enter customer request (e.g. Refund TXN-8801)..."
                  className="flex-1 bg-zinc-50 border border-zinc-200 rounded-xl px-4 py-2.5 text-sm text-zinc-950 placeholder:text-zinc-400 focus:outline-none focus:border-indigo-500 focus:bg-white transition"
                />
                <button
                  type="submit"
                  disabled={isStreaming || !input.trim()}
                  className="px-5 py-2.5 rounded-xl bg-zinc-950 hover:bg-zinc-800 disabled:opacity-40 text-white text-sm font-medium flex items-center gap-2 transition"
                >
                  <Send className="h-4 w-4" />
                  {isStreaming ? "Running..." : "Send"}
                </button>
              </form>
            </section>

            {/* Right Panel: Live Agent Pipeline */}
            <aside className="lg:col-span-5 bg-white border border-zinc-200 rounded-2xl p-5 flex flex-col min-h-0 overflow-y-auto shadow-sm">
              <div className="flex items-center justify-between mb-4 shrink-0">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 flex items-center gap-2">
                  <Activity className="h-4 w-4 text-indigo-600" />
                  Live Agent Pipeline
                </h2>
                <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-zinc-100 text-zinc-600 border border-zinc-200 font-medium">
                  LangGraph SSE
                </span>
              </div>

              <div className="space-y-3">
                {PIPELINE_NODES.map((node, i) => {
                  const step = traceSteps[node.id];
                  return (
                    <div
                      key={node.id}
                      className={`p-4 rounded-xl border transition-all ${
                        step?.status === "paused"
                          ? "bg-amber-50 border-amber-300"
                          : step?.status === "done"
                          ? "bg-emerald-50/70 border-emerald-200"
                          : "bg-zinc-50/60 border-zinc-200"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          <span className="h-6 w-6 rounded-md bg-white border border-zinc-200 text-[11px] font-mono flex items-center justify-center text-zinc-700 font-semibold">
                            0{i + 1}
                          </span>
                          <div>
                            <div className="text-sm font-medium text-zinc-950">{node.label}</div>
                            <div className="text-[11px] text-zinc-500">{node.sub}</div>
                          </div>
                        </div>
                        {step?.status === "done" && (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                        )}
                        {step?.status === "paused" && (
                          <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 animate-pulse" />
                        )}
                        {!step && <Clock className="h-4 w-4 text-zinc-400 shrink-0" />}
                      </div>

                      {step?.intent && (
                        <div className="mt-3 pt-2.5 border-t border-zinc-200/80 text-xs text-zinc-600 flex items-center justify-between">
                          <span>Extracted Intent</span>
                          <span className="font-mono text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded border border-indigo-200">
                            {step.intent}
                          </span>
                        </div>
                      )}
                      {step?.decision && (
                        <div className="mt-3 pt-2.5 border-t border-zinc-200/80 space-y-1.5">
                          <div className="flex items-center justify-between text-xs">
                            <span className="text-zinc-600">Policy Decision</span>
                            <span className="font-semibold text-amber-700">{step.decision}</span>
                          </div>
                          {step.decision_reason && (
                            <p className="text-xs text-zinc-700 leading-relaxed bg-white p-2.5 rounded-lg border border-zinc-200">
                              {step.decision_reason}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </aside>
          </main>
        )}

        {/* View 2: Ops Supervisor Console */}
        {activeTab === "console" && (
          <main className="flex-1 overflow-y-auto p-6 max-w-[1440px] w-full mx-auto space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="p-5 rounded-2xl bg-white border border-zinc-200 shadow-sm">
                <div className="text-xs text-zinc-500 font-medium">Pending HITL Approvals</div>
                <div className="text-2xl font-semibold text-zinc-950 mt-1">{approvals.length}</div>
              </div>
              <div className="p-5 rounded-2xl bg-white border border-zinc-200 shadow-sm">
                <div className="text-xs text-zinc-500 font-medium">Total KES Under Review</div>
                <div className="text-2xl font-semibold text-amber-600 mt-1">
                  KES {totalKesPending.toLocaleString()}
                </div>
              </div>
              <div className="p-5 rounded-2xl bg-white border border-zinc-200 shadow-sm">
                <div className="text-xs text-zinc-500 font-medium">Hard Cap Enforcement</div>
                <div className="text-2xl font-semibold text-emerald-600 mt-1">KES 5,000 Max Auto</div>
              </div>
            </div>

            <section className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-zinc-950 mb-4 flex items-center gap-2">
                <Layers className="h-4 w-4 text-amber-600" />
                Awaiting Supervisor Decision
              </h2>

              {approvals.length === 0 ? (
                <div className="py-12 text-center text-sm text-zinc-500">
                  No tickets currently awaiting supervisor approval.
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {approvals.map((item) => (
                    <div
                      key={item.ticket_id}
                      className="p-5 rounded-xl bg-zinc-50/70 border border-zinc-200 space-y-4"
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <div className="font-semibold text-zinc-950">{item.user_name}</div>
                          <div className="text-xs text-zinc-500 mt-0.5">
                            {item.kyc_tier} • {item.account_status}
                          </div>
                        </div>
                        <span className="px-3 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200">
                          {item.currency} {item.amount?.toLocaleString()}
                        </span>
                      </div>

                      <div className="text-xs text-zinc-600 space-y-2">
                        <div className="flex items-center justify-between">
                          <span>Transaction</span>
                          <span className="font-mono text-zinc-900">
                            {item.transaction_id} ({item.txn_status}, {item.txn_age_days}d old)
                          </span>
                        </div>
                        <div className="p-3 rounded-lg bg-white border border-zinc-200 text-zinc-700 leading-relaxed">
                          {item.policy_reason}
                        </div>
                      </div>

                      <div className="flex gap-2.5 pt-1">
                        <button
                          onClick={() => handleDecision(item.thread_id, true)}
                          className="flex-1 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition"
                        >
                          <CheckCircle2 className="h-4 w-4" />
                          Approve Refund
                        </button>
                        <button
                          onClick={() => handleDecision(item.thread_id, false)}
                          className="flex-1 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition"
                        >
                          <XCircle className="h-4 w-4" />
                          Reject Request
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </main>
        )}

        {/* View 3: Audit & Compliance */}
        {activeTab === "audit" && (
          <main className="flex-1 overflow-y-auto p-6 max-w-[1440px] w-full mx-auto">
            <section className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-zinc-950 mb-4">
                Immutable Audit Log (Latest 25 Events)
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-zinc-500 border-b border-zinc-200">
                    <tr>
                      <th className="py-3 pr-4 font-medium">Timestamp</th>
                      <th className="py-3 pr-4 font-medium">Thread ID</th>
                      <th className="py-3 pr-4 font-medium">Node</th>
                      <th className="py-3 pr-4 font-medium">Action</th>
                      <th className="py-3 pr-4 font-medium">Approved By</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {auditLogs.map((log) => (
                      <tr key={log.id} className="hover:bg-zinc-50 transition">
                        <td className="py-3 pr-4 text-zinc-500 whitespace-nowrap">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="py-3 pr-4 font-mono text-zinc-700">{log.thread_id}</td>
                        <td className="py-3 pr-4 text-zinc-700">{log.agent_node}</td>
                        <td className="py-3 pr-4">
                          <span
                            className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                              log.action_taken === "SECURITY_ALERT"
                                ? "bg-rose-100 text-rose-800"
                                : "bg-emerald-100 text-emerald-800"
                            }`}
                          >
                            {log.action_taken}
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-zinc-700">{log.approved_by || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </main>
        )}
      </div>
    </div>
  );
}
