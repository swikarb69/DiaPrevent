import React, { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  AlertOctagon,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  MessageSquarePlus,
  Send,
} from "lucide-react";
import { ApiRequestError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  CoachConversation,
  CoachConversationListResponse,
  CoachMessage,
  CoachMessageListResponse,
  CoachMessageSendResponse,
} from "../types/api";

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
  const [creatingConv, setCreatingConv] = useState(false);
  const [sending, setSending] = useState(false);
  const [consenting, setConsenting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const coachEligible = Boolean(profile?.eligibility?.eligible_for_ai_coach);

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
          setError(err instanceof ApiRequestError ? err.message : "Failed to load conversations.");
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

  useEffect(() => {
    if (!activeConvId) {
      setMessages([]);
      return;
    }
    let active = true;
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
          setError(err instanceof ApiRequestError ? err.message : "Failed to load message thread.");
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [activeConvId, authorizedRequest]);

  const handleGrantCoachConsent = async () => {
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
      setError(err instanceof ApiRequestError ? err.message : "Failed to record consent.");
    } finally {
      setConsenting(false);
    }
  };

  const handleStartConversation = async (assessmentId: string | null = null) => {
    setError(null);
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
      setError(err instanceof ApiRequestError ? err.message : "Could not start conversation.");
    } finally {
      setCreatingConv(false);
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = prompt.trim();
    if (!cleaned || !activeConvId) return;

    setError(null);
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
      setError(err instanceof ApiRequestError ? err.message : "Coach request failed.");
    } finally {
      setSending(false);
    }
  };

  if (loading) {
    return <p className="text-sm text-slate-600">Loading AI Health Coach...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">AI Health Coach</h1>
          <p className="text-sm text-slate-600">
            Retrieval-grounded CDC, NIDDK, ADA, and WHO health literacy guidance tailored to your pathway.
          </p>
        </div>

        {coachEligible && (
          <div className="flex gap-2">
            {prelinkedAssessmentId && (
              <button
                type="button"
                disabled={creatingConv}
                onClick={() => handleStartConversation(prelinkedAssessmentId)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-brand-600 bg-brand-50 px-3.5 py-2 text-xs font-semibold text-brand-800 hover:bg-brand-100 disabled:opacity-50"
              >
                <MessageSquarePlus className="h-4 w-4" />
                Discuss Linked Assessment
              </button>
            )}
            <button
              type="button"
              disabled={creatingConv}
              onClick={() => handleStartConversation(null)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              <MessageSquarePlus className="h-4 w-4" />
              {creatingConv ? "Starting..." : "New Conversation"}
            </button>
          </div>
        )}
      </div>

      {!coachEligible && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-950">
          <h2 className="font-semibold">AI Coach Consent Required (`ai_coach_disclaimer`)</h2>
          <p className="mt-1">
            To start or send messages to the AI Health Coach, explicitly accept the AI Health Coach disclaimer. DiaPrevent strips email, name, user UUIDs, and raw probabilities before sending prompts to any configured LLM provider and enforces pre/post medical safety rules.
          </p>
          <button
            type="button"
            onClick={handleGrantCoachConsent}
            disabled={consenting}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <CheckCircle2 className="h-4 w-4" />
            {consenting ? "Saving Consent..." : "Accept AI Coach Disclaimer (v2026.1)"}
          </button>
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          {error}
        </div>
      )}

      {coachEligible && (
        <div className="grid gap-4 lg:grid-cols-12">
          <aside className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm lg:col-span-4">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Your Conversations ({conversations.length})
            </h2>
            {conversations.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">
                No conversations yet. Start a new thread to ask educational questions.
              </p>
            ) : (
              <ul className="mt-3 space-y-2">
                {conversations.map((conv) => (
                  <li key={conv.id}>
                    <button
                      type="button"
                      onClick={() => setActiveConvId(conv.id)}
                      className={`w-full rounded-xl border px-3 py-2.5 text-left text-xs transition ${
                        activeConvId === conv.id
                          ? "border-brand-500 bg-brand-50 text-brand-950"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-semibold">{conv.title ?? "Untitled Thread"}</div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        {conv.pathway_mode} &bull; {new Date(conv.updated_at).toLocaleDateString()}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>

          <section className="flex min-h-[420px] flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-8">
            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              {!activeConvId ? (
                <p className="text-sm text-slate-500">
                  Select or create a conversation on the left to begin.
                </p>
              ) : messages.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500">
                  Ask about HbA1c / fasting glucose lab testing, nutrition, physical activity, or understanding your survey operating-point category.
                </div>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`rounded-2xl p-4 text-sm ${
                      msg.role === "user"
                        ? "ml-8 bg-brand-600 text-white"
                        : msg.emergency_triggered
                          ? "mr-4 border-2 border-rose-500 bg-rose-50 text-rose-950"
                          : "mr-4 border border-slate-200 bg-slate-50 text-slate-900"
                    }`}
                  >
                    {msg.emergency_triggered && (
                      <div className="mb-2 flex items-center gap-2 font-bold text-rose-800">
                        <AlertOctagon className="h-5 w-5" />
                        Urgent Safety Guidance Triggered
                      </div>
                    )}
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>

                    {msg.citations.length > 0 && (
                      <div className="mt-3 border-t border-slate-200/80 pt-2.5">
                        <p className="mb-1 flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          <BookOpen className="h-3.5 w-3.5" /> Grounded Public-Health Sources
                        </p>
                        <ul className="space-y-1 text-xs">
                          {msg.citations.map((cit) => (
                            <li key={cit.source_id}>
                              <a
                                href={cit.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline"
                              >
                                {cit.title}
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {msg.role !== "user" && (
                      <p className="mt-2 text-[11px] text-slate-500">{msg.disclaimer}</p>
                    )}
                  </div>
                ))
              )}
            </div>

            {activeConvId && (
              <form onSubmit={handleSend} className="border-t border-slate-200 p-4">
                <div className="flex gap-2">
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
                    className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={sending || !prompt.trim()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                  >
                    <Send className="h-4 w-4" />
                    {sending ? "Sending..." : "Send"}
                  </button>
                </div>
                <p className="mt-1.5 text-[11px] text-slate-500">
                  Educational information only — never medical advice, diagnosis, or prescription dosing.
                </p>
              </form>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
