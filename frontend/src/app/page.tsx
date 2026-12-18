"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Bookmark,
  Loader2,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { Conversation, ConversationContent } from "@/components/ui/conversation";
import {
  AssistantMessage,
  TraceDrawer,
  UserMessage,
} from "@/components/ui/ai-actions";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

type ChatResponse = {
  answer: string;
  status: string;
  sources: string[];
  tool_names: string[];
  model_calls: number;
  latency_s: number;
};

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  question?: string;
  status?: string;
  sources?: string[];
  toolNames?: string[];
  modelCalls?: number;
  latencyS?: number;
  feedback?: "like" | "dislike" | null;
};

type Finding = {
  timestamp?: string;
  question?: string;
  summary?: string;
  status?: string;
  symbols?: string[];
};

const STARTERS: { label: string; prompt: string }[] = [
  {
    label: "Gold price & signal",
    prompt: "What is the current gold price and signal?",
  },
  { label: "Analyze HBL stock", prompt: "Analyze HBL stock" },
  { label: "HBL in Jan 2024", prompt: "HBL in Jan 2024" },
];

const PROGRESS_STEPS = [
  "Planning query",
  "Searching PSX & ChromaDB / live market",
  "Checking facts",
  "Writing response",
];

function newId() {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function ProgressCard({ active }: { active: boolean }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    if (!active) {
      setStep(0);
      return;
    }
    const timer = setInterval(() => {
      setStep((s) => Math.min(s + 1, PROGRESS_STEPS.length - 1));
    }, 2600);
    return () => clearInterval(timer);
  }, [active]);

  if (!active) return null;
  return (
    <div className="flex w-full items-start gap-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm">
        <Sparkles className="h-4 w-4" />
      </div>
      <div className="w-full max-w-md rounded-3xl rounded-tl-md border border-slate-200 bg-white p-4 shadow-[0_2px_10px_rgba(15,23,42,0.04)]">
        <div className="mb-2 flex items-center gap-2 text-xs font-medium text-slate-500">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" />
          Researching…
        </div>
        <ol className="space-y-1.5">
          {PROGRESS_STEPS.map((label, index) => {
            const done = index < step;
            const current = index === step;
            return (
              <li
                key={label}
                className={`flex items-center gap-2 text-sm transition-colors ${
                  current
                    ? "font-medium text-slate-900"
                    : done
                      ? "text-slate-500"
                      : "text-slate-400"
                }`}
              >
                <span
                  className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border text-[9px] ${
                    current
                      ? "border-blue-500 bg-blue-50 text-blue-600"
                      : done
                        ? "border-violet-400 bg-violet-50 text-violet-600"
                        : "border-slate-200"
                  }`}
                >
                  {done ? "✓" : current ? "•" : ""}
                </span>
                <span className={current ? "pakfin-step-active" : ""}>{label}</span>
              </li>
            );
          })}
        </ol>
      </div>
    </div>
  );
}

export default function Home() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [threadId, setThreadId] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [watched, setWatched] = useState<string[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [symbolInput, setSymbolInput] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [sharedId, setSharedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadMemory = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/memory`);
      if (!res.ok) return;
      const data = await res.json();
      setWatched(Array.isArray(data.watched_symbols) ? data.watched_symbols : []);
      setFindings(Array.isArray(data.past_findings) ? data.past_findings : []);
    } catch {
      // backend may still be starting
    }
  }, []);

  useEffect(() => {
    setThreadId((current) => current || newId());
    loadMemory();
  }, [loadMemory]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const callChat = useCallback(
    async (question: string): Promise<ChatResponse | null> => {
      try {
        const res = await fetch(`${API_BASE}/api/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, thread_id: threadId }),
        });
        if (!res.ok) {
          let detail = `Request failed (${res.status})`;
          try {
            const body = await res.json();
            if (body?.detail) detail = String(body.detail);
          } catch {
            // ignore
          }
          setError(detail);
          return null;
        }
        return (await res.json()) as ChatResponse;
      } catch {
        setError("Could not reach the PakFin API at " + API_BASE + ".");
        return null;
      }
    },
    [threadId],
  );

  const send = useCallback(
    async (raw?: string) => {
      const question = (raw ?? input).trim();
      if (!question || loading) return;
      setInput("");
      setError(null);
      const userMsg: ChatMessage = {
        id: newId(),
        role: "user",
        content: question,
      };
      setMessages((prev) => [...prev, userMsg]);
      setLoading(true);
      const response = await callChat(question);
      setLoading(false);
      if (!response) return;
      const assistantMsg: ChatMessage = {
        id: newId(),
        role: "assistant",
        content: response.answer,
        question,
        status: response.status,
        sources: response.sources,
        toolNames: response.tool_names,
        modelCalls: response.model_calls,
        latencyS: response.latency_s,
        feedback: null,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      loadMemory();
    },
    [callChat, input, loading, loadMemory],
  );

  const retry = useCallback(
    async (messageId: string, question: string) => {
      if (loading) return;
      setError(null);
      setLoading(true);
      const response = await callChat(question);
      setLoading(false);
      if (!response) return;
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? {
                ...m,
                content: response.answer,
                status: response.status,
                sources: response.sources,
                toolNames: response.tool_names,
                modelCalls: response.model_calls,
                latencyS: response.latency_s,
                feedback: null,
              }
            : m,
        ),
      );
      loadMemory();
    },
    [callChat, loading, loadMemory],
  );

  const rate = useCallback(
    async (message: ChatMessage, rating: "like" | "dislike") => {
      setMessages((prev) =>
        prev.map((m) => (m.id === message.id ? { ...m, feedback: rating } : m)),
      );
      try {
        await fetch(`${API_BASE}/api/memory/feedback`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message_id: message.id,
            question: message.question || "",
            rating,
          }),
        });
      } catch {
        // feedback is best effort
      }
    },
    [],
  );

  const copyMessage = useCallback(async (message: ChatMessage) => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopiedId(message.id);
      setTimeout(() => setCopiedId((id) => (id === message.id ? null : id)), 1500);
    } catch {
      // clipboard unavailable
    }
  }, []);

  const shareMessage = useCallback(async (message: ChatMessage) => {
    const summary = [
      message.question ? `Q: ${message.question}` : "",
      `A: ${message.content}`,
      "",
      "— PakFin financial research (educational, not financial advice)",
    ]
      .filter(Boolean)
      .join("\n");
    try {
      await navigator.clipboard.writeText(summary);
      setSharedId(message.id);
      setTimeout(() => setSharedId((id) => (id === message.id ? null : id)), 1500);
    } catch {
      // clipboard unavailable
    }
  }, []);

  const startNewChat = () => {
    setThreadId(newId());
    setMessages([]);
    setError(null);
    setInput("");
  };

  const addSymbol = async () => {
    const symbol = symbolInput.trim().toUpperCase();
    if (!symbol) return;
    setSymbolInput("");
    try {
      const res = await fetch(`${API_BASE}/api/memory/symbols`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbol }),
      });
      if (res.ok) {
        const data = await res.json();
        setWatched(data.watched_symbols || []);
      }
    } catch {
      // ignore
    }
  };

  const removeSymbol = async (symbol: string) => {
    try {
      const res = await fetch(
        `${API_BASE}/api/memory/symbols/${encodeURIComponent(symbol)}`,
        { method: "DELETE" },
      );
      if (res.ok) {
        const data = await res.json();
        setWatched(data.watched_symbols || []);
      }
    } catch {
      // ignore
    }
  };

  const empty = messages.length === 0 && !loading;

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[#F8FAFC] text-slate-900">
      {/* Sidebar */}
      <aside
        className={`${
          sidebarOpen ? "flex w-72" : "hidden"
        } shrink-0 flex-col border-r border-slate-200 bg-white/80 backdrop-blur`}
      >
        <div className="flex items-center justify-between px-4 py-4">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm">
              <Sparkles className="h-4 w-4" />
            </span>
            <span className="bg-gradient-to-r from-blue-600 to-violet-600 bg-clip-text text-lg font-bold tracking-tight text-transparent">
              PakFin
            </span>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Collapse sidebar"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        </div>

        <div className="px-3">
          <button
            type="button"
            onClick={startNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-3 py-2 text-sm font-medium text-white shadow-sm transition-opacity hover:opacity-90"
          >
            <Plus className="h-4 w-4" /> New Chat
          </button>
        </div>

        <div className="mt-5 flex-1 space-y-6 overflow-y-auto px-3 pb-5">
          <section>
            <h3 className="mb-2 flex items-center gap-1.5 px-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <Bookmark className="h-3.5 w-3.5" /> Watched Symbols
            </h3>
            <div className="flex gap-1.5">
              <input
                value={symbolInput}
                onChange={(e) => setSymbolInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") addSymbol();
                }}
                placeholder="Add symbol e.g. HBL"
                className="min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm outline-none placeholder:text-slate-400 focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
              />
              <button
                type="button"
                onClick={addSymbol}
                className="rounded-lg border border-slate-200 bg-white px-2.5 text-sm font-medium text-slate-700 hover:border-blue-300 hover:text-blue-600"
              >
                Add
              </button>
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {watched.length === 0 && (
                <span className="px-1 text-xs text-slate-400">No watched symbols yet.</span>
              )}
              {watched.map((symbol) => (
                <span
                  key={symbol}
                  className="inline-flex items-center gap-1 rounded-full border border-blue-100 bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700"
                >
                  {symbol}
                  <button
                    type="button"
                    onClick={() => removeSymbol(symbol)}
                    aria-label={`Remove ${symbol}`}
                    className="rounded-full p-0.5 hover:bg-blue-100"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          </section>

          <section>
            <h3 className="mb-2 flex items-center gap-1.5 px-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <Trash2 className="h-3.5 w-3.5" /> Saved Findings
            </h3>
            <div className="space-y-1.5">
              {findings.length === 0 && (
                <span className="block px-1 text-xs text-slate-400">
                  Findings you research will appear here.
                </span>
              )}
              {findings.slice(0, 8).map((finding, idx) => (
                <div
                  key={`${finding.timestamp || idx}`}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-2"
                >
                  <p className="line-clamp-2 text-xs font-medium text-slate-700">
                    {finding.question || "Saved finding"}
                  </p>
                  {finding.status && (
                    <span className="mt-1 inline-block rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-slate-500">
                      {finding.status}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </section>
        </div>
      </aside>

      {/* Main */}
      <main className="relative flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 px-4 py-3 md:px-6">
          {!sidebarOpen ? (
            <>
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open sidebar"
                className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm">
                  <Sparkles className="h-4 w-4" />
                </span>
                <span className="bg-gradient-to-r from-blue-600 to-violet-600 bg-clip-text text-lg font-bold tracking-tight text-transparent">
                  PakFin
                </span>
              </div>
              <button
                type="button"
                onClick={startNewChat}
                aria-label="New Chat"
                title="New Chat"
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 shadow-sm transition-colors hover:border-blue-300 hover:text-blue-600"
              >
                <Plus className="h-4 w-4" />
              </button>
            </>
          ) : (
            <span className="text-sm font-medium text-slate-500 md:hidden">PakFin</span>
          )}
        </header>

        <div className="flex-1 overflow-y-auto px-4 pb-44 pt-2 md:px-8">
          {empty ? (
            <div className="mx-auto flex min-h-[55vh] w-full max-w-3xl flex-col items-center justify-center text-center">
              <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-lg shadow-blue-200">
                <Sparkles className="h-7 w-7" />
              </div>
              <h1 className="text-3xl font-bold tracking-tight md:text-4xl">
                <span className="bg-gradient-to-r from-blue-600 via-violet-600 to-sky-500 bg-clip-text text-transparent">
                  PakFin
                </span>
              </h1>
              <p className="mt-3 text-lg font-medium text-slate-800">
                Hello — what are we researching today?
              </p>
              <p className="mt-1 text-sm text-slate-500">
                Knowledge-grounded research for PSX, gold, and markets
              </p>
              <div className="mt-8 flex flex-wrap items-center justify-center gap-2.5">
                {STARTERS.map((starter) => (
                  <button
                    key={starter.label}
                    type="button"
                    onClick={() => send(starter.prompt)}
                    className="rounded-2xl border border-blue-100 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 shadow-sm transition-all hover:-translate-y-0.5 hover:border-violet-200 hover:text-blue-600 hover:shadow-md"
                  >
                    {starter.label}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <Conversation>
              <ConversationContent>
                {messages.map((message) =>
                  message.role === "user" ? (
                    <UserMessage key={message.id} content={message.content} />
                  ) : (
                    <div key={message.id} className="flex flex-col">
                      <AssistantMessage
                        content={message.content}
                        feedback={message.feedback}
                        copied={copiedId === message.id}
                        shared={sharedId === message.id}
                        disabled={loading}
                        onRetry={() => retry(message.id, message.question || "")}
                        onLike={() => rate(message, "like")}
                        onDislike={() => rate(message, "dislike")}
                        onCopy={() => copyMessage(message)}
                        onShare={() => shareMessage(message)}
                      />
                      <TraceDrawer
                        toolNames={message.toolNames || []}
                        sources={message.sources || []}
                        modelCalls={message.modelCalls || 0}
                        latencyS={message.latencyS || 0}
                      />
                    </div>
                  ),
                )}
                <ProgressCard active={loading} />
                {error && (
                  <div className="mx-auto w-full max-w-3xl rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
                    {error}
                  </div>
                )}
                <div ref={bottomRef} />
              </ConversationContent>
            </Conversation>
          )}
        </div>

        {/* Input bar */}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#F8FAFC] via-[#F8FAFC] to-transparent px-4 pb-5 pt-10 md:px-8">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="pointer-events-auto mx-auto flex w-full max-w-3xl items-end gap-2 rounded-3xl border border-slate-200 bg-white p-2 pl-4 shadow-[0_8px_30px_rgba(37,99,235,0.10)] focus-within:border-blue-300 focus-within:ring-2 focus-within:ring-blue-100"
          >
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              rows={1}
              placeholder="Ask about any PSX stock, gold, or market trend..."
              className="max-h-32 min-h-[40px] flex-1 resize-none bg-transparent py-2 text-[15px] text-slate-800 outline-none placeholder:text-slate-400"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Send message"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <ArrowUp className="h-4 w-4" />
              )}
            </button>
          </form>
          <p className="pointer-events-auto mx-auto mt-2 max-w-3xl text-center text-[11px] text-slate-400">
            Educational research only — not financial advice.
          </p>
        </div>
      </main>
    </div>
  );
}
