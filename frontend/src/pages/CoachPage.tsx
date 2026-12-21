import React, { useCallback, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  AlertOctagon,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  MessageSquareHeart,
  MessageSquarePlus,
  Send,
} from "lucide-react";
import { LoadingBlock, PageHeader, StateNotice } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import type {
  CoachConversation,
  CoachConversationListResponse,
  CoachMessage,
  CoachMessageListResponse,
  CoachMessageSendResponse,
} from "../types/api";
import { formatApiErrorMessage, formatPathway } from "../utils/labels";

const STARTER_TOPICS: string[] = [
  "What blood tests do clinicians use to evaluate prediabetes or diabetes?",
  "What daily physical activity goals support cardiometabolic health?",
  "How should I interpret a research operating-point band responsibly?",
];

export function CoachPage() {
  const { profile, authorizedRequest, refreshProfile } = useAuth();
  const location = useLocation();
  const prelinkedAssessmentId =
    (location.state as { assessmentId?: string } | null)?.assessmentId ?? null;

  const [conversations, setConversations] = useState<CoachConversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<CoachMessage[]>([]);
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [creatingConv, setCreatingConv] = useState(false);
  const [sending, setSending] = useState(false);
  const [consenting, setConsenting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);
  const threadEndRef = useRef<HTMLDivElement | null>(null);

  const coachEligible = Boolean(profile?.eligibility?.eligible_for_ai_coach);

  const loadConversations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await authorizedRequest<CoachConversationListResponse>("/coach/conversations");
      setConversations(res.items);
      if (res.items.length > 0) {
        setActiveConvId((prev) => prev ?? res.items[0].id);
      }
    } catch (err) {
      setError(formatApiErrorMessage(err, "Failed to load conversations."));
    } finally {
      setLoading(false);
    }
  }, [authorizedRequest]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await authorizedRequest<CoachConversationListResponse>("/coach/conversations");
        if (active) {
          setConversations(res.items);
          if (res.items.length > 0) {
            setActiveConvId(res.items[0].id);
          }
        }
      } catch (err) {
        if (active) {
          setError(formatApiErrorMessage(err, "Failed to load conversations."));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [authorizedRequest]);

  const loadMessages = useCallback(
    async (convId: string) => {
      setLoadingMessages(true);
      setError(null);
      try {
        const res = await authorizedRequest<CoachMessageListResponse>(
          `/coach/conversations/${convId}/messages`
        );
        setMessages(res.messages);
      } catch (err) {
        setError(formatApiErrorMessage(err, "Failed to load message thread."));
      } finally {
        setLoadingMessages(false);
      }
    },
    [authorizedRequest]
  );

  useEffect(() => {
    if (!activeConvId) {
      setMessages([]);
      return;
    }
    let active = true;
    setLoadingMessages(true);
    (async () => {
      try {
        const res = await authorizedRequest<CoachMessageListResponse>(
          `/coach/conversations/${activeConvId}/messages`
        );
        if (active) {
          setMessages(res.messages);
        }
      } catch (err) {
        if (active) {
          setError(formatApiErrorMessage(err, "Failed to load message thread."));
        }
      } finally {
        if (active) {
          setLoadingMessages(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [activeConvId, authorizedRequest]);

  useEffect(() => {
    if (messages.length > 0 && threadEndRef.current && typeof threadEndRef.current.scrollIntoView === "function") {
      threadEndRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [messages.length]);

  const handleGrantCoachConsent = async () => {
    if (consenting) return;
    setConsenting(true);
    setError(null);
    try {
      await authorizedRequest("/privacy/consents", {
        method: "POST",
        body: {
          consent_type: "ai_coach_disclaimer",
          policy_version: "2026.1",
          accepted: true,
        },
      });
      await refreshProfile();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Failed to record consent."));
    } finally {
      setConsenting(false);
    }
  };

  const handleStartConversation = async (assessmentId: string | null = null) => {
    if (creatingConv) return;
    setError(null);
    setLastFailedPrompt(null);
    setCreatingConv(true);
    try {
      const created = await authorizedRequest<CoachConversation>("/coach/conversations", {
        method: "POST",
        body: {
          assessment_id: assessmentId,
          title: assessmentId ? "Assessment Guidance Session" : "Preventive Health Q&A",
        },
      });
      setConversations((prev) => [created, ...prev]);
      setActiveConvId(created.id);
      setMessages([]);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not start conversation."));
    } finally {
      setCreatingConv(false);
    }
  };

  const sendMessageContent = async (rawText: string) => {
    const cleaned = rawText.trim();
    if (!cleaned || !activeConvId || sending) return;

    setError(null);
    setLastFailedPrompt(null);
    setSending(true);
    try {
      const res = await authorizedRequest<CoachMessageSendResponse>(
        `/coach/conversations/${activeConvId}/messages`,
        {
          method: "POST",
          body: { content: cleaned },
        }
      );
      setMessages((prev) => [...prev, res.user_message, res.message]);
      setPrompt("");
    } catch (err) {
      setLastFailedPrompt(cleaned);
      setError(formatApiErrorMessage(err, "Coach request failed."));
    } finally {
      setSending(false);
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    await sendMessageContent(prompt);
  };

  if (loading) {
    return <LoadingBlock label="Loading AI Health Coach threads..." />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<MessageSquareHeart className="h-6 w-6 text-brand-600 dark:text-brand-400" aria-hidden="true" />}
        title="AI Health Coach"
        subtitle="Retrieval-grounded CDC, NIDDK, ADA, and WHO health literacy guidance tailored to your active pathway. Educational only — never overrides ML findings or diagnoses."
        actions={
          coachEligible ? (
            <>
              {prelinkedAssessmentId && (
                <button
                  type="button"
                  disabled={creatingConv}
                  onClick={() => handleStartConversation(prelinkedAssessmentId)}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-brand-600 bg-brand-50 px-3.5 py-2 text-xs font-semibold text-brand-800 hover:bg-brand-100 disabled:opacity-50 dark:border-brand-400 dark:bg-brand-950/50 dark:text-brand-200 dark:hover:bg-brand-900/60"
                >
                  <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
                  Discuss Linked Assessment
                </button>
              )}
              <button
                type="button"
                disabled={creatingConv}
                onClick={() => handleStartConversation(null)}
                className="dp-btn-primary text-xs"
              >
                <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
                {creatingConv ? "Starting..." : "New Conversation"}
              </button>
            </>
          ) : undefined
        }
      />

      {!coachEligible && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-950 dark:border-amber-700/70 dark:bg-amber-950/40 dark:text-amber-100">
          <h2 className="font-semibold">AI Coach Consent Required (ai_coach_disclaimer)</h2>
          <p className="mt-1 leading-relaxed">
            To start or send messages to the AI Health Coach, explicitly accept the AI Health Coach disclaimer. DiaPrevent strips email, name, user UUIDs, and raw probabilities before sending prompts to any configured LLM provider and enforces pre/post medical safety rules.
          </p>
          <button
            type="button"
            onClick={handleGrantCoachConsent}
            disabled={consenting}
            className="dp-btn-primary mt-4"
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {consenting ? "Saving Consent..." : "Accept AI Coach Disclaimer (v2026.1)"}
          </button>
        </div>
      )}

      {error && (
        <StateNotice
          tone="error"
          onRetry={
            lastFailedPrompt
              ? () => {
                  void sendMessageContent(lastFailedPrompt);
                }
              : activeConvId
                ? () => {
                    void loadMessages(activeConvId);
                  }
                : () => {
                    void loadConversations();
                  }
          }
          retryLabel={lastFailedPrompt ? "Retry Send" : "Retry"}
        >
          {error}
        </StateNotice>
      )}

      {coachEligible && (
        <div className="grid gap-4 lg:grid-cols-12">
          <aside className="dp-card p-4 lg:col-span-4">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Your Conversations ({conversations.length})
            </h2>
            {conversations.length === 0 ? (
              <p className="mt-3 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                No conversations yet. Click <strong>New Conversation</strong> above to begin an educational thread.
              </p>
            ) : (
              <ul className="mt-3 max-h-60 space-y-2 overflow-y-auto lg:max-h-[420px]">
                {conversations.map((conv) => (
                  <li key={conv.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setError(null);
                        setLastFailedPrompt(null);
                        setActiveConvId(conv.id);
                      }}
                      aria-current={activeConvId === conv.id ? "true" : undefined}
                      className={`w-full rounded-xl border px-3 py-2.5 text-left text-xs transition ${
                        activeConvId === conv.id
                          ? "border-brand-500 bg-brand-50 text-brand-950 dark:border-brand-400 dark:bg-brand-950/50 dark:text-brand-100"
                          : "border-slate-200 text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800/70"
                      }`}
                    >
                      <div className="font-semibold">{conv.title ?? "Untitled Thread"}</div>
                      <div className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-400">
                        {formatPathway(conv.pathway_mode)} &bull;{" "}
                        {new Date(conv.updated_at).toLocaleDateString()}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>

          <section className="dp-card flex min-h-[430px] flex-col lg:col-span-8">
            <div className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
              {!activeConvId ? (
                <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">
                  Select an existing conversation or start a new one to ask preventive health questions. Urgent symptom checks work deterministically even before an LLM provider is configured.
                </div>
              ) : loadingMessages ? (
                <LoadingBlock label="Loading conversation messages..." />
              ) : messages.length === 0 ? (
                <div className="space-y-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/60 p-5 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-900/50 dark:text-slate-200">
                  <p className="text-center text-slate-600 dark:text-slate-300">
                    Ask about HbA1c / fasting glucose lab testing, nutrition, physical activity, or understanding your survey operating-point category.
                  </p>
                  <div className="flex flex-wrap justify-center gap-2">
                    {STARTER_TOPICS.map((topic) => (
                      <button
                        key={topic}
                        type="button"
                        onClick={() => setPrompt(topic)}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-left text-xs font-medium text-slate-700 hover:border-brand-500 hover:bg-brand-50 hover:text-brand-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-brand-400 dark:hover:bg-brand-950/50 dark:hover:text-brand-200"
                      >
                        {topic}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <article
                    key={msg.id}
                    className={`rounded-2xl p-4 text-sm ${
                      msg.role === "user"
                        ? "ml-6 bg-brand-600 text-white dark:bg-brand-500 dark:text-slate-950 sm:ml-12"
                        : msg.emergency_triggered
                          ? "mr-2 border-2 border-rose-500 bg-rose-50 text-rose-950 dark:border-rose-400 dark:bg-rose-950/50 dark:text-rose-100 sm:mr-6"
                          : "mr-2 border border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-100 sm:mr-6"
                    }`}
                  >
                    {msg.emergency_triggered && (
                      <div className="mb-2 flex items-center gap-2 font-bold text-rose-800 dark:text-rose-200">
                        <AlertOctagon className="h-5 w-5 shrink-0" aria-hidden="true" />
                        Urgent Safety Guidance Triggered
                      </div>
                    )}
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>

                    {msg.citations.length > 0 && (
                      <div className="mt-3 border-t border-slate-200/80 pt-2.5 dark:border-slate-700">
                        <p className="mb-1 flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                          <BookOpen className="h-3.5 w-3.5" aria-hidden="true" /> Grounded Public-Health Sources
                        </p>
                        <ul className="space-y-1 text-xs">
                          {msg.citations.map((cit) => (
                            <li key={cit.source_id}>
                              <a
                                href={cit.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline dark:text-brand-300"
                              >
                                {cit.title}
                                <ExternalLink className="h-3 w-3" aria-hidden="true" />
                              </a>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {msg.role !== "user" && (
                      <p className="mt-2 text-[11px] text-slate-600 dark:text-slate-400">{msg.disclaimer}</p>
                    )}
                  </article>
                ))
              )}
              <div ref={threadEndRef} />
            </div>

            {activeConvId && (
              <form onSubmit={handleSend} className="border-t border-slate-200 p-4 dark:border-slate-700">
                <div className="flex flex-col gap-2 sm:flex-row">
                  <label htmlFor="coach-prompt-input" className="sr-only">
                    Educational health question
                  </label>
                  <input
                    id="coach-prompt-input"
                    type="text"
                    maxLength={2000}
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder="Ask an educational question (max 2000 chars)..."
                    className="dp-input flex-1"
                  />
                  <button
                    type="submit"
                    disabled={sending || !prompt.trim()}
                    className="dp-btn-primary shrink-0"
                  >
                    <Send className="h-4 w-4" aria-hidden="true" />
                    {sending ? "Sending..." : "Send"}
                  </button>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                  <span>
                    Educational information only — never medical advice, diagnosis, or prescription dosing.
                  </span>
                  <span className="tabular-nums">{prompt.length} / 2000</span>
                </div>
              </form>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
