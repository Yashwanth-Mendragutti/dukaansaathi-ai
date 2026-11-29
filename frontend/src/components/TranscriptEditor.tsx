import { Send } from "lucide-react";

interface TranscriptEditorProps {
  transcript: string;
  originalTranscript: string | null;
  detectedLanguage: string | null;
  onChange: (val: string) => void;
  onSubmit: () => void;
  loading: boolean;
  submitLabel: string;
}

export function TranscriptEditor({
  transcript,
  originalTranscript,
  detectedLanguage,
  onChange,
  onSubmit,
  loading,
  submitLabel,
}: TranscriptEditorProps) {
  return (
    <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm space-y-2">
      <div className="flex items-center justify-between">
        <label className="text-xs font-semibold uppercase tracking-wide text-stone-500">
          Transcript (Editable)
        </label>
        {detectedLanguage && (
          <span className="text-[11px] px-2 py-0.5 rounded bg-stone-100 text-stone-700 font-medium">
            Detected: {detectedLanguage}
          </span>
        )}
      </div>
      <textarea
        rows={2}
        value={transcript}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Speak or type here... e.g. Ramesh ko 2 kilo chawal aur 1 litre tel diya, 100 rupaye liye, baaki udhaar."
        className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#14532D]"
      />
      {originalTranscript && originalTranscript !== transcript && (
        <p className="text-[11px] text-stone-500">
          Original speech: <span className="italic">{originalTranscript}</span>
        </p>
      )}
      <div className="flex justify-end">
        <button
          type="button"
          onClick={onSubmit}
          disabled={loading || !transcript.trim()}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-[#14532D] hover:bg-emerald-900 text-white text-sm font-semibold disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
          <span>{loading ? "Processing..." : submitLabel}</span>
        </button>
      </div>
    </div>
  );
}
