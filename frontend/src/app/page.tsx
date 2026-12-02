"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Send,
  ShieldCheck,
  Sparkles,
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
  { id: "triage", label: "Triage Agent" },
  { id: "context_gatherer", label: "DB & Policy RAG" },
  { id: "policy_evaluator", label: "Policy Evaluator" },
  { id: "action_executor", label: "Action / Approval Gate" },
  { id: "responder", label: "Customer Responder" },
];

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<"portal" | "console">("portal");
  const [scenarios, setScenarios] = useState<DemoScenario[]>([]);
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
      .then((r) => r.json())
      .then((data) => Array.isArray(data) && setScenarios(data))
      .catch(() => {});
  }, []);

  const fetchConsoleData = async () => {
    setLoadingConsole(true);
    try {
      const [appRes, logRes] = await Promise.all([
        fetch(`${API_BASE}/api/approvals`),
        fetch(`${API_BASE}/api/audit-logs`),
      ]);
      if (appRes.ok) setApprovals(await appRes.json());
      if (logRes.ok) setAuditLogs(await logRes.json());
    } finally {
      setLoadingConsole(false);
    }
  };

  useEffect(() => {
    if (activeTab === "console") {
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
                content: `Paused for Human Supervisor Approval (Thread: ${payload.thread_id}). Reason: ${payload.decision_reason}`,
              },
            ]);
          } else if (eventType === "final_message") {
            setMessages((prev) => [
              ...prev,
              { role: "assistant", content: payload.content },
            ]);
          }
        }
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "system", content: `Error connecting to backend: ${String(err)}` },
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

  return (
    <div className="min-h-screen flex flex-col bg-[#090d16] text-slate-100">
      {/* Top Navbar */}
      <header className="border-b border-slate-800 bg-[#0d1322] px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center">
            <ShieldCheck className="h-5 w-5 text-emerald-400" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight">SteweyAI Ops Platform</h1>
            <p className="text-xs text-slate-400">Autonomous KES Customer Operations & HITL Governance</p>
          </div>
        </div>

        <nav className="flex items-center gap-2 bg-slate-900/80 p-1 rounded-lg border border-slate-800">
          <button
            onClick={() => setActiveTab("portal")}
            className={`px-4 py-1.5 rounded-md text-sm font-medium transition ${
              activeTab === "portal"
                ? "bg-emerald-600 text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Customer Support Portal
          </button>
          <button
            onClick={() => setActiveTab("console")}
            className={`px-4 py-1.5 rounded-md text-sm font-medium transition flex items-center gap-2 ${
              activeTab === "console"
                ? "bg-emerald-600 text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Ops Supervisor Console
            {approvals.length > 0 && (
              <span className="px-1.5 py-0.5 text-xs rounded-full bg-amber-500 text-slate-950 font-bold">
                {approvals.length}
              </span>
            )}
          </button>
        </nav>
      </header>

      {/* Main Content */}
      {activeTab === "portal" ? (
        <main className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-6 p-6 max-w-7xl w-full mx-auto">
          {/* Left/Center: Chat + Quick Test Scenarios */}
          <section className="lg:col-span-7 flex flex-col bg-[#0d1322] border border-slate-800 rounded-xl overflow-hidden">
            <div className="p-4 border-b border-slate-800 bg-slate-900/50">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-400 mb-2">
                <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
                Quick Test Scenarios
              </div>
              <div className="flex flex-wrap gap-2">
                {scenarios.map((s) => (
                  <button
                    key={s.transaction_id}
                    onClick={() => setInput(s.prompt)}
                    className="text-xs px-3 py-1.5 rounded-full bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition"
                    title={s.description}
                  >
                    {s.label} ({s.transaction_id})
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 p-4 space-y-4 overflow-y-auto min-h-[420px]">
              {messages.length === 0 && (
                <div className="h-full flex flex-col items-center justify-center text-slate-500 text-sm text-center py-16">
                  <Activity className="h-8 w-8 mb-2 text-slate-600" />
                  <p>Select a Quick Test Scenario above or enter a customer request below.</p>
                </div>
              )}
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[85%] rounded-xl px-4 py-3 text-sm whitespace-pre-wrap ${
                      m.role === "user"
                        ? "bg-emerald-600 text-white"
                        : m.role === "system"
                        ? "bg-amber-500/15 border border-amber-500/40 text-amber-200"
                        : "bg-slate-800/90 border border-slate-700 text-slate-100"
                    }`}
                  >
                    {m.content}
                  </div>
                </div>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage();
              }}
              className="p-4 border-t border-slate-800 bg-slate-900/50 flex gap-2"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about a KES refund, dispute, or KYC limit (e.g. TXN-8801)..."
                className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-emerald-500"
              />
              <button
                type="submit"
                disabled={isStreaming || !input.trim()}
                className="px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-medium flex items-center gap-2 transition"
              >
                <Send className="h-4 w-4" />
                {isStreaming ? "Running..." : "Send"}
              </button>
            </form>
          </section>

          {/* Right Panel: Live Agent Trace */}
          <aside className="lg:col-span-5 bg-[#0d1322] border border-slate-800 rounded-xl p-5 flex flex-col">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                <Activity className="h-4 w-4 text-emerald-400" />
                Live Agent Trace
              </h2>
              <span className="text-xs text-slate-500 font-mono">{threadId}</span>
            </div>

            <div className="space-y-3">
              {PIPELINE_NODES.map((node) => {
                const step = traceSteps[node.id];
                return (
                  <div
                    key={node.id}
                    className={`p-3.5 rounded-lg border transition ${
                      step?.status === "paused"
                        ? "bg-amber-500/10 border-amber-500/40"
                        : step?.status === "done"
                        ? "bg-emerald-500/10 border-emerald-500/30"
                        : "bg-slate-900/60 border-slate-800"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium text-slate-200">{node.label}</span>
                      {step?.status === "done" && (
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      )}
                      {step?.status === "paused" && (
                        <AlertTriangle className="h-4 w-4 text-amber-400" />
                      )}
                      {!step && <Clock className="h-4 w-4 text-slate-600" />}
                    </div>
                    {step?.intent && (
                      <p className="text-xs text-slate-400 mt-1">
                        Intent: <span className="text-emerald-300 font-mono">{step.intent}</span>
                      </p>
                    )}
                    {step?.decision && (
                      <p className="text-xs text-slate-300 mt-1">
                        Decision: <span className="font-semibold text-amber-300">{step.decision}</span>
                      </p>
                    )}
                    {step?.decision_reason && (
                      <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                        {step.decision_reason}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          </aside>
        </main>
      ) : (
        <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">
          {/* Ops Supervisor Console: Pending Approvals */}
          <section className="bg-[#0d1322] border border-slate-800 rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <UserCheck className="h-5 w-5 text-amber-400" />
                Pending Human-in-the-Loop Approvals
              </h2>
              <button
                onClick={fetchConsoleData}
                className="text-xs px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700"
              >
                {loadingConsole ? "Refreshing..." : "Refresh"}
              </button>
            </div>

            {approvals.length === 0 ? (
              <p className="text-sm text-slate-500 py-6 text-center">
                No tickets currently awaiting supervisor approval.
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {approvals.map((item) => (
                  <div
                    key={item.ticket_id}
                    className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-3"
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <p className="font-semibold text-slate-100">{item.user_name}</p>
                        <p className="text-xs text-slate-400">
                          KYC: <span className="text-slate-200">{item.kyc_tier}</span> • Status:{" "}
                          <span className="text-slate-200">{item.account_status}</span>
                        </p>
                      </div>
                      <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30">
                        {item.currency} {item.amount?.toLocaleString()}
                      </span>
                    </div>

                    <div className="text-xs text-slate-400 space-y-1">
                      <p>
                        Transaction: <span className="font-mono text-slate-200">{item.transaction_id}</span> (
                        {item.txn_status}, {item.txn_age_days}d old)
                      </p>
                      <p className="text-slate-300 bg-slate-950/60 p-2.5 rounded border border-slate-800">
                        {item.policy_reason}
                      </p>
                    </div>

                    <div className="flex gap-2 pt-1">
                      <button
                        onClick={() => handleDecision(item.thread_id, true)}
                        className="flex-1 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        Approve Refund
                      </button>
                      <button
                        onClick={() => handleDecision(item.thread_id, false)}
                        className="flex-1 py-2 rounded-lg bg-rose-600/80 hover:bg-rose-600 text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition"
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

          {/* Compliance & Audit Trail */}
          <section className="bg-[#0d1322] border border-slate-800 rounded-xl p-6">
            <h2 className="text-base font-semibold mb-4">Compliance & Audit Trail (Latest 25)</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2 pr-4">Time</th>
                    <th className="py-2 pr-4">Thread</th>
                    <th className="py-2 pr-4">Node</th>
                    <th className="py-2 pr-4">Action</th>
                    <th className="py-2 pr-4">Approved By</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {auditLogs.map((log) => (
                    <tr key={log.id} className="text-slate-300">
                      <td className="py-2.5 pr-4 text-slate-500">
                        {new Date(log.created_at).toLocaleString()}
                      </td>
                      <td className="py-2.5 pr-4 font-mono">{log.thread_id}</td>
                      <td className="py-2.5 pr-4">{log.agent_node}</td>
                      <td className="py-2.5 pr-4 font-semibold text-emerald-300">
                        {log.action_taken}
                      </td>
                      <td className="py-2.5 pr-4">{log.approved_by || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </main>
      )}
    </div>
  );
}
