import { useEffect, useMemo, useRef, useState } from "react";
import {
  Bot,
  Send,
  User,
  Sparkles,
  RefreshCw,
  Trash2,
  Copy,
  Check,
  PanelLeftClose,
  PanelLeftOpen,
  AlertTriangle,
  Database,
  ShieldCheck,
  RotateCcw,
  Cpu,
  TrendingUp,
  Truck,
  Lightbulb,
} from "lucide-react";

import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { formatRoleLabel } from "../utils/formatters";
import { ALL_ROLES, CLINICAL_SUPPLY_ROLES, hasRole } from "../utils/roles";
import StatusBadge from "../components/ui/StatusBadge";
import HealthcareImage from "../components/media/HealthcareImage";

const PROMPT_GROUPS = [
  {
    category: "Stockouts & Expiry",
    icon: AlertTriangle,
    allowedRoles: CLINICAL_SUPPLY_ROLES,
    prompts: [
      "Which medicines have critical stockout risks?",
      "Which medicines have high expiry risks?",
    ],
  },
  {
    category: "Redistribution",
    icon: Truck,
    allowedRoles: CLINICAL_SUPPLY_ROLES,
    prompts: ["Show pending redistribution transfers."],
  },
  {
    category: "Procurement & Forecasts",
    icon: TrendingUp,
    allowedRoles: ALL_ROLES,
    prompts: [
      "What are the urgent procurement recommendations?",
      "What does the demand forecast indicate?",
      "Give me an overall district summary.",
    ],
  },
];

function formatTime(dateInput) {
  if (!dateInput) return "";
  const d = new Date(dateInput);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function renderInlineBold(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong
          key={idx}
          className="font-semibold text-slate-900 dark:text-white"
        >
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

/**
 * Lightweight, safe formatter for multi-line AI responses.
 */
function FormattedResponse({ content }) {
  const lines = String(content || "").split(/\r?\n/);
  const blocks = [];
  let listBuffer = null;

  const flushList = () => {
    if (listBuffer) {
      blocks.push(listBuffer);
      listBuffer = null;
    }
  };

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim();

    if (!line) {
      flushList();
      return;
    }

    const bulletMatch = line.match(/^[-*•]\s+(.*)$/);
    const orderedMatch = line.match(/^\d+[.)]\s+(.*)$/);

    if (bulletMatch) {
      if (!listBuffer || listBuffer.type !== "ul") {
        flushList();
        listBuffer = { type: "ul", items: [], key: `ul-${index}` };
      }
      listBuffer.items.push(bulletMatch[1]);
      return;
    }

    if (orderedMatch) {
      if (!listBuffer || listBuffer.type !== "ol") {
        flushList();
        listBuffer = { type: "ol", items: [], key: `ol-${index}` };
      }
      listBuffer.items.push(orderedMatch[1]);
      return;
    }

    flushList();

    if (/^#{1,3}\s+/.test(line)) {
      blocks.push({
        type: "heading",
        text: line.replace(/^#{1,3}\s+/, ""),
        key: `h-${index}`,
      });
    } else {
      blocks.push({
        type: "p",
        text: line,
        key: `p-${index}`,
      });
    }
  });

  flushList();

  return (
    <div className="space-y-2.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
      {blocks.map((block) => {
        if (block.type === "heading") {
          return (
            <h4
              key={block.key}
              className="pt-1 text-sm font-bold text-slate-900 dark:text-white"
            >
              {renderInlineBold(block.text)}
            </h4>
          );
        }

        if (block.type === "ul") {
          return (
            <ul key={block.key} className="list-disc space-y-1 pl-5">
              {block.items.map((item, idx) => (
                <li key={idx}>{renderInlineBold(item)}</li>
              ))}
            </ul>
          );
        }

        if (block.type === "ol") {
          return (
            <ol key={block.key} className="list-decimal space-y-1 pl-5">
              {block.items.map((item, idx) => (
                <li key={idx}>{renderInlineBold(item)}</li>
              ))}
            </ol>
          );
        }

        return <p key={block.key}>{renderInlineBold(block.text)}</p>;
      })}
    </div>
  );
}

export default function Chatbot() {
  const { user } = useAuth();

  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [panelOpen, setPanelOpen] = useState(true);
  const [mobilePromptsOpen, setMobilePromptsOpen] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState(null);
  const [inputHint, setInputHint] = useState("");

  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  const visiblePromptGroups = useMemo(
    () =>
      PROMPT_GROUPS.filter((group) => hasRole(user, group.allowedRoles)),
    [user]
  );

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // Auto-grow textarea height smoothly up to 140px
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [question]);

  const sendMessage = async (text = question) => {
    const userQuestion = text.trim();
    if (loading) return;

    if (!userQuestion) return;

    if (userQuestion.length < 3) {
      setInputHint("Please enter at least 3 characters for your question.");
      return;
    }

    setInputHint("");
    setMobilePromptsOpen(false);

    const userMsg = {
      role: "user",
      content: userQuestion,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setLoading(true);

    try {
      const response = await api.post("/api/chatbot/ask", {
        question: userQuestion,
      });

      const answer =
        response.data?.answer ||
        response.data?.message ||
        "I couldn't generate an answer for this question.";

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: answer,
          topic: response.data?.identified_topic,
          source: response.data?.source,
          aiModel: response.data?.ai_model,
          timestamp: new Date().toISOString(),
        },
      ]);
    } catch (err) {
      const errorMessage =
        err.response?.data?.detail ||
        "Sorry, I couldn't process your request. Please try again.";

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: errorMessage,
          error: true,
          retryQuestion: userQuestion,
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = async (text, idx) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIndex(idx);
      setTimeout(() => {
        setCopiedIndex((curr) => (curr === idx ? null : curr));
      }, 1800);
    } catch {
      // ignore clipboard permissions error
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const clearChat = () => {
    if (loading) return;
    setMessages([]);
    setInputHint("");
    setMobilePromptsOpen(false);
  };

  return (
    <div className="mr-card flex h-[calc(100dvh-146px)] min-h-[500px] overflow-hidden rounded-2xl">
      {/* Left Collapsible Context & Prompt Panel (Desktop) */}
      {panelOpen && (
        <aside className="hidden w-80 shrink-0 flex-col border-r border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] lg:flex">
          <div className="flex items-center justify-between border-b border-white/10 bg-[#0a192f] px-5 py-4 text-white">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-500/20 text-cyan-300 ring-1 ring-blue-400/30">
                <Sparkles size={16} />
              </div>
              <div>
                <p className="text-sm font-bold text-white">Copilot Context</p>
                <p className="text-[11px] text-slate-300">
                  PostgreSQL + Gemini context
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setPanelOpen(false)}
              title="Collapse prompt panel"
              aria-label="Collapse prompt panel"
              className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
            >
              <PanelLeftClose size={16} />
            </button>
          </div>

          <div className="flex-1 space-y-5 overflow-y-auto p-4">
            {/* Session Scope Card */}
            <div className="mr-card rounded-xl p-3.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                Active Session Scope
              </p>
              <div className="mt-2.5 space-y-2 text-xs">
                <div className="flex items-center gap-2 text-slate-700 dark:text-slate-200">
                  <ShieldCheck
                    size={14}
                    className="shrink-0 text-blue-600 dark:text-cyan-400"
                  />
                  <span className="font-semibold">
                    {formatRoleLabel(user?.role)}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
                  <Database
                    size={14}
                    className="shrink-0 text-emerald-600 dark:text-emerald-400"
                  />
                  <span>
                    {user?.facility_id
                      ? `Scoped to Facility ${user.facility_id}`
                      : "Role-Authorized District Scope"}
                  </span>
                </div>
              </div>
            </div>

            {/* Starter Prompt Groups */}
            <div className="space-y-4">
              {visiblePromptGroups.map((group) => {
                const GroupIcon = group.icon;
                return (
                  <div key={group.category}>
                    <div className="mb-2 flex items-center gap-1.5 px-1 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      <GroupIcon size={12} className="text-blue-600 dark:text-cyan-400" />
                      <span>{group.category}</span>
                    </div>
                    <div className="space-y-1.5">
                      {group.prompts.map((prompt) => (
                        <button
                          key={prompt}
                          type="button"
                          disabled={loading}
                          onClick={() => sendMessage(prompt)}
                          className="mr-card w-full rounded-xl px-3 py-2.5 text-left text-xs font-medium text-slate-700 transition hover:border-blue-400/50 hover:bg-blue-50/70 hover:text-blue-700 disabled:opacity-50 dark:text-slate-200 dark:hover:bg-blue-500/15 dark:hover:text-cyan-200"
                        >
                          {prompt}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="border-t border-[var(--mr-border)] bg-[var(--mr-surface)] px-4 py-3 text-[11px] text-slate-500 dark:text-slate-400">
            Authorized records are retrieved from PostgreSQL per query via{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-[10px] dark:bg-[#112748] dark:text-cyan-300">
              /api/chatbot/ask
            </code>
            .
          </div>
        </aside>
      )}

      {/* Right Main Chat Workspace */}
      <div className="flex min-w-0 flex-1 flex-col bg-[var(--mr-surface)]">
        {/* Top Copilot Header */}
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-[var(--mr-border)] bg-[var(--mr-surface)] px-4 py-3.5 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            {!panelOpen && (
              <button
                type="button"
                onClick={() => setPanelOpen(true)}
                title="Show context & prompts"
                aria-label="Show context & prompts"
                className="mr-btn-secondary hidden h-9 w-9 shrink-0 items-center justify-center rounded-xl lg:flex"
              >
                <PanelLeftOpen size={17} />
              </button>
            )}

            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#0f2744] to-blue-600 text-white shadow-xs ring-1 ring-blue-500/20">
              <Bot size={20} />
            </div>

            <div className="min-w-0">
              <h1 className="truncate text-base font-bold text-slate-900 dark:text-white">
                MediRaksha AI Copilot
              </h1>
              <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
                <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500" />
                <span className="truncate font-medium">
                  Decision-support assistant · PostgreSQL + Gemini
                </span>
              </div>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {/* Mobile quick-prompts drawer toggle */}
            <button
              type="button"
              onClick={() => setMobilePromptsOpen((prev) => !prev)}
              className="mr-btn-secondary inline-flex h-9 items-center gap-1.5 rounded-xl px-2.5 text-xs font-semibold lg:hidden"
              aria-expanded={mobilePromptsOpen}
            >
              <Lightbulb size={14} className="text-blue-600 dark:text-cyan-400" />
              <span>Prompts</span>
            </button>

            <button
              type="button"
              onClick={clearChat}
              disabled={loading || messages.length === 0}
              className="mr-btn-secondary inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-xs font-semibold hover:!border-red-300 hover:!bg-red-50 hover:!text-red-600 disabled:opacity-45 dark:hover:!border-red-500/40 dark:hover:!bg-red-500/15 dark:hover:!text-red-300"
            >
              <Trash2 size={14} />
              <span className="hidden sm:inline">Clear Chat</span>
            </button>
          </div>
        </div>

        {/* Collapsible Mobile Prompt Drawer */}
        {mobilePromptsOpen && (
          <div className="border-b border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] p-3 lg:hidden">
            <div className="flex flex-wrap gap-1.5">
              {visiblePromptGroups
                .flatMap((g) => g.prompts)
                .map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={loading}
                    onClick={() => sendMessage(prompt)}
                    className="mr-card rounded-full px-3 py-1.5 text-left text-xs font-medium text-slate-700 transition hover:border-blue-400/50 hover:text-blue-700 disabled:opacity-50 dark:text-slate-200 dark:hover:text-cyan-300"
                  >
                    {prompt}
                  </button>
                ))}
            </div>
          </div>
        )}

        {/* Message Stream or Empty State */}
        <div className="min-h-0 flex-1 overflow-y-auto bg-[var(--mr-surface-subtle)] p-4 sm:p-6">
          {messages.length === 0 ? (
            <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center py-4 text-center">
              <div className="w-full max-w-xs">
                <HealthcareImage
                  category="Healthcare professionals"
                  aspectClass="aspect-[16/9]"
                  badge="Healthcare Copilot"
                  alt="Healthcare professionals and supply coordination team"
                  compact
                />
              </div>
              <h2 className="mt-4 text-lg font-bold text-slate-900 dark:text-white sm:text-xl">
                Ask MediRaksha AI about your supply chain
              </h2>
              <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400 sm:text-sm">
                Ask questions about stockout risks, near-expiry batches,
                redistribution proposals, procurement priorities, or demand
                forecasts within your role scope.
              </p>

              {/* Starter Prompts on Empty State */}
              <div className="mt-6 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2">
                {visiblePromptGroups
                  .flatMap((g) => g.prompts)
                  .map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      disabled={loading}
                      onClick={() => sendMessage(prompt)}
                      className="mr-card rounded-xl px-4 py-3 text-left text-xs font-medium text-slate-700 transition hover:border-blue-400/50 hover:bg-blue-50/60 hover:text-blue-700 dark:text-slate-200 dark:hover:bg-blue-500/15 dark:hover:text-cyan-200"
                    >
                      {prompt}
                    </button>
                  ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-4xl space-y-5">
              {messages.map((message, index) => {
                const isUser = message.role === "user";

                return (
                  <div
                    key={index}
                    className={`animate-mr-fade flex gap-3 ${
                      isUser ? "justify-end" : "justify-start"
                    }`}
                  >
                    {!isUser && (
                      <div
                        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                          message.error
                            ? "bg-red-100 text-red-600 dark:bg-red-500/20 dark:text-red-300"
                            : "bg-[#0f2744] text-blue-300 ring-1 ring-blue-400/25"
                        }`}
                      >
                        {message.error ? (
                          <AlertTriangle size={17} />
                        ) : (
                          <Bot size={18} />
                        )}
                      </div>
                    )}

                    <div
                      className={`group max-w-[88%] rounded-2xl px-4 py-3.5 sm:max-w-[80%] ${
                        isUser
                          ? "rounded-br-sm bg-gradient-to-br from-blue-600 to-blue-700 text-white shadow-xs"
                          : message.error
                            ? "rounded-bl-sm border border-red-200 bg-red-50 text-red-800 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200"
                            : "mr-card rounded-bl-sm text-slate-800 dark:text-slate-100"
                      }`}
                    >
                      {isUser ? (
                        <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">
                          {message.content}
                        </p>
                      ) : message.error ? (
                        <div className="space-y-2">
                          <p className="text-sm font-medium">{message.content}</p>
                          {message.retryQuestion && (
                            <button
                              type="button"
                              onClick={() => sendMessage(message.retryQuestion)}
                              disabled={loading}
                              className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-red-700"
                            >
                              <RotateCcw size={12} />
                              <span>Retry</span>
                            </button>
                          )}
                        </div>
                      ) : (
                        <FormattedResponse content={message.content} />
                      )}

                      {/* Message Footer: Timestamp, Topic/Source/Model Badges, Copy */}
                      <div
                        className={`mt-3 flex flex-wrap items-center justify-between gap-2 border-t pt-2 text-[11px] ${
                          isUser
                            ? "border-white/15 text-blue-100"
                            : "border-[var(--mr-border)] text-slate-400"
                        }`}
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          {message.timestamp && (
                            <span className="num-tabular">
                              {formatTime(message.timestamp)}
                            </span>
                          )}

                          {!isUser && message.topic && (
                            <StatusBadge
                              status="INFO"
                              label={`Topic: ${message.topic}`}
                              dot={false}
                            />
                          )}

                          {!isUser && message.source && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-[#112748] dark:text-slate-300">
                              <Database size={10} />
                              {message.source}
                            </span>
                          )}

                          {!isUser && message.aiModel && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-[#112748] dark:text-slate-300">
                              <Cpu size={10} />
                              {message.aiModel}
                            </span>
                          )}
                        </div>

                        {!isUser && !message.error && (
                          <button
                            type="button"
                            onClick={() => handleCopy(message.content, index)}
                            aria-label="Copy response"
                            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-white/10 dark:hover:text-white"
                          >
                            {copiedIndex === index ? (
                              <>
                                <Check
                                  size={12}
                                  className="text-emerald-600 dark:text-emerald-400"
                                />
                                <span className="text-emerald-600 dark:text-emerald-400">
                                  Copied
                                </span>
                              </>
                            ) : (
                              <>
                                <Copy size={12} />
                                <span>Copy</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </div>

                    {isUser && (
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700 dark:bg-[#112748] dark:text-slate-200">
                        <User size={17} />
                      </div>
                    )}
                  </div>
                );
              })}

              {loading && (
                <div className="animate-mr-fade flex items-start gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#0f2744] text-blue-300 ring-1 ring-blue-400/25">
                    <Bot size={18} />
                  </div>
                  <div className="mr-card flex items-center gap-2.5 rounded-2xl rounded-bl-sm px-4 py-3 text-sm text-slate-600 dark:text-slate-300">
                    <RefreshCw
                      size={15}
                      className="animate-spin text-blue-600 dark:text-cyan-400"
                    />
                    <span>
                      Querying authorized supply-chain records &amp; generating
                      response...
                    </span>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Auto-growing Input Area + Grounding Indicator */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="shrink-0 border-t border-[var(--mr-border)] bg-[var(--mr-surface)] px-4 pt-3 pb-2.5 sm:px-6"
        >
          {inputHint && (
            <p className="mx-auto mb-2 max-w-4xl text-xs font-medium text-amber-700 dark:text-amber-300">
              {inputHint}
            </p>
          )}

          <div className="mx-auto flex max-w-4xl items-end gap-2.5">
            <div className="mr-input flex min-w-0 flex-1 items-end rounded-2xl px-3.5 py-2">
              <textarea
                ref={textareaRef}
                rows={1}
                value={question}
                onChange={(e) => {
                  setQuestion(e.target.value);
                  if (inputHint) setInputHint("");
                }}
                onKeyDown={handleKeyDown}
                placeholder="Ask about stockouts, expiry, transfers, procurement, or forecasts..."
                maxLength={1000}
                disabled={loading}
                className="max-h-[140px] w-full resize-none bg-transparent py-1 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:opacity-50 dark:text-white"
              />
            </div>

            <button
              type="submit"
              disabled={!question.trim() || loading}
              aria-label="Send message"
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-xs transition hover:bg-blue-700 disabled:opacity-45"
            >
              <Send size={18} />
            </button>
          </div>

          <div className="mx-auto mt-1.5 flex max-w-4xl items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
            <span>Enter to send · Shift+Enter for new line</span>
            <span className="num-tabular">{question.length}/1000</span>
          </div>

          {/* Grounding & Source Indicator */}
          <div className="mx-auto mt-2.5 flex max-w-4xl flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] px-3 py-2 text-[11px]">
            <div className="flex min-w-0 items-center gap-2 text-slate-600 dark:text-slate-300">
              <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500" />
              <Database
                size={13}
                className="shrink-0 text-blue-600 dark:text-cyan-400"
              />
              <span className="leading-snug">
                Responses generated by Gemini using authorized PostgreSQL
                supply-chain records and role context.
              </span>
            </div>

            <span className="shrink-0 rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-500 ring-1 ring-slate-200 dark:bg-[#0d1f3a] dark:text-slate-300 dark:ring-white/10">
              Decision-Support
            </span>
          </div>
        </form>
      </div>
    </div>
  );
}
