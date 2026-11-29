import { useEffect, useRef, useState } from "react";
import { CheckCircle2, MessageSquare, RotateCcw } from "lucide-react";
import { api, ApiError } from "../services/api";
import type { ConversationMessageResponse, TranscriptionResponse } from "../types/api";
import { VoiceRecorder } from "../components/VoiceRecorder";
import { TranscriptEditor } from "../components/TranscriptEditor";
import { TransactionGuardian } from "../components/TransactionGuardian";
import { TransactionPreview } from "../components/TransactionPreview";
import { TRANSLATIONS, UILang } from "../i18n/translations";

interface VoicePageProps {
  lang: UILang;
  speak: (text: string, voiceLang?: "hi-IN" | "en-IN") => void;
  stopSpeech: () => void;
}

const QUICK_PROMPTS = [
  "Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar.",
  "Ramesh ne 100 nahi, 150 rupaye diye the.",
  "Ramesh ne purane udhaar ke 50 rupaye cash diye.",
  "Aaj kitni bikri hui?",
  "Aaj cash kitna aaya?",
  "Ramesh ka kitna udhaar baaki hai?",
];

export function VoicePage({ lang, speak, stopSpeech }: VoicePageProps) {
  const t = TRANSLATIONS[lang];
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [transcript, setTranscript] = useState("");
  const [originalTranscript, setOriginalTranscript] = useState<string | null>(null);
  const [detectedLanguage, setDetectedLanguage] = useState<string | null>(null);
  const [messages, setMessages] = useState<Array<{ role: "merchant" | "system"; text: string }>>([]);
  const [latestResponse, setLatestResponse] = useState<ConversationMessageResponse | null>(null);
  const [acknowledgedCodes, setAcknowledgedCodes] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Preserve same idempotency key per draft+version confirmation attempt
  const idempotencyKeyRef = useRef<string | null>(null);

  const initSession = async () => {
    setError(null);
    const res = await api.createConversation();
    setSessionId(res.session_id);
    setMessages([]);
    setLatestResponse(null);
    setAcknowledgedCodes([]);
    idempotencyKeyRef.current = null;
    return res.session_id;
  };

  useEffect(() => {
    initSession().catch((e) => setError(e instanceof Error ? e.message : "Failed to start session"));
  }, []);

  const handleTranscribed = (res: TranscriptionResponse) => {
    setTranscript(res.transcript);
    setOriginalTranscript(res.transcript);
    setDetectedLanguage(res.language);
  };

  const submitTranscript = async (textToSend?: string) => {
    const content = (textToSend ?? transcript).trim();
    if (!content) return;
    setLoading(true);
    setError(null);
    try {
      const sid = sessionId || (await initSession());
      setMessages((prev) => [...prev, { role: "merchant", text: content }]);
      const res = await api.sendMessage(sid, content, originalTranscript || undefined);
      setLatestResponse(res);
      setMessages((prev) => [...prev, { role: "system", text: res.suggested_response_text }]);
      speak(res.suggested_response_text, "hi-IN");
      setTranscript("");
      setOriginalTranscript(null);
      setAcknowledgedCodes([]);
      if (res.draft_id && res.draft_version) {
        idempotencyKeyRef.current = `ui-${sid}-d${res.draft_id}-v${res.draft_version}-${Date.now()}`;
      }
    } catch (err) {
      if (err instanceof ApiError && (err.errorCode === "SESSION_NOT_FOUND" || err.errorCode === "SESSION_EXPIRED")) {
        await initSession();
        setError("Session expired and was reset. Please submit your message again.");
      } else {
        setError(err instanceof Error ? err.message : "Failed to process message");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async () => {
    if (!sessionId || !latestResponse?.draft_version) return;
    setConfirming(true);
    setError(null);
    try {
      const key =
        idempotencyKeyRef.current ||
        `ui-${sessionId}-d${latestResponse.draft_id}-v${latestResponse.draft_version}`;
      idempotencyKeyRef.current = key;
      const res = await api.confirmConversation(
        sessionId,
        latestResponse.draft_version,
        key,
        acknowledgedCodes
      );
      setLatestResponse(res);
      setMessages((prev) => [...prev, { role: "system", text: res.suggested_response_text }]);
      speak(res.suggested_response_text, "hi-IN");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Confirmation failed");
    } finally {
      setConfirming(false);
    }
  };

  const handleCancel = async () => {
    if (!sessionId) return;
    setConfirming(true);
    try {
      const res = await api.cancelConversation(sessionId);
      setLatestResponse(res);
      setMessages((prev) => [...prev, { role: "system", text: res.suggested_response_text }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cancel failed");
    } finally {
      setConfirming(false);
    }
  };

  const toggleAck = (code: string) => {
    setAcknowledgedCodes((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );
  };

  const findings = latestResponse?.validation_findings || [];
  const hasBlocking = findings.some((f) => f.blocks_confirmation);
  const missingAcks = findings
    .filter((f) => f.requires_acknowledgment)
    .some((f) => !acknowledgedCodes.includes(f.code));
  const canConfirm = Boolean(latestResponse?.requires_explicit_confirmation && !hasBlocking && !missingAcks);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-stone-900">{t.navVoice}</h2>
        <button
          type="button"
          onClick={initSession}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-stone-300 bg-white text-xs font-medium text-stone-700 hover:bg-stone-50"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span>{t.newTransaction}</span>
        </button>
      </div>

      <VoiceRecorder
        onTranscribed={handleTranscribed}
        onBeforeRecord={stopSpeech}
        startLabel={t.startRecording}
        stopLabel={t.stopRecording}
        cancelLabel={t.cancelRecording}
      />

      <TranscriptEditor
        transcript={transcript}
        originalTranscript={originalTranscript}
        detectedLanguage={detectedLanguage}
        onChange={setTranscript}
        onSubmit={() => submitTranscript()}
        loading={loading}
        submitLabel={t.processTranscript}
      />

      {/* Quick Demo Prompts */}
      <div className="flex flex-wrap gap-1.5">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => setTranscript(q)}
            className="text-[11px] px-2.5 py-1 rounded-full bg-white border border-stone-200 text-stone-700 hover:border-[#14532D] hover:text-[#14532D]"
          >
            {q}
          </button>
        ))}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {/* Clarification Question */}
      {latestResponse?.clarification_question && (
        <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 space-y-2">
          <div className="text-sm font-bold text-amber-900">{latestResponse.clarification_question}</div>
          <div className="flex flex-wrap gap-2">
            {findings
              .filter((f) => f.severity === "clarification" && f.options)
              .flatMap((f) => f.options || [])
              .map((opt, i) => {
                const label = String(opt.name || opt.method || opt.id || "");
                return (
                  <button
                    key={i}
                    type="button"
                    onClick={() => submitTranscript(label)}
                    className="px-3 py-1.5 rounded-lg bg-white border border-amber-300 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                  >
                    {label}
                  </button>
                );
              })}
          </div>
        </div>
      )}

      {/* Guardian & Preview */}
      {latestResponse &&
        latestResponse.draft_id &&
        latestResponse.conversation_state !== "committed" &&
        latestResponse.conversation_state !== "cancelled" && (
          <TransactionGuardian
            findings={findings}
            acknowledgedCodes={acknowledgedCodes}
            onToggleAck={toggleAck}
            title={t.guardianTitle}
          />
        )}

      {latestResponse?.structured_preview && latestResponse.conversation_state !== "committed" && (
        <TransactionPreview
          intent={latestResponse.intent}
          preview={latestResponse.structured_preview}
          requiresConfirmation={latestResponse.requires_explicit_confirmation}
          canConfirm={canConfirm}
          confirming={confirming}
          onConfirm={handleConfirm}
          onCancel={handleCancel}
          confirmLabel={t.confirmTransaction}
          cancelLabel={t.cancelTransaction}
          title={t.previewTitle}
        />
      )}

      {latestResponse?.conversation_state === "committed" && (
        <div className="bg-emerald-50 border border-emerald-300 rounded-xl p-4 flex items-center gap-3 text-emerald-900">
          <CheckCircle2 className="w-6 h-6 text-emerald-700 shrink-0" />
          <div className="text-sm">
            <div className="font-bold">{latestResponse.suggested_response_text}</div>
            {Boolean(latestResponse.structured_preview?.transaction_ref) && (
              <div className="text-xs mt-0.5">
                Reference: <span className="font-mono">{String(latestResponse.structured_preview?.transaction_ref)}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Conversation Log */}
      {messages.length > 0 && (
        <div className="bg-white border border-stone-200 rounded-xl p-4 space-y-2 shadow-sm">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-stone-500 uppercase">
            <MessageSquare className="w-3.5 h-3.5" />
            <span>Conversation</span>
          </div>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`text-xs px-3 py-2 rounded-lg max-w-[85%] ${
                  m.role === "merchant"
                    ? "bg-[#14532D] text-white ml-auto"
                    : "bg-stone-100 text-stone-800"
                }`}
              >
                {m.text}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
