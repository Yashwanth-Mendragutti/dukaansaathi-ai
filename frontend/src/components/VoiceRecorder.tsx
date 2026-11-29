import { useEffect, useRef, useState } from "react";
import { Mic, Square, X } from "lucide-react";
import { api, ApiError } from "../services/api";
import type { TranscriptionResponse } from "../types/api";

interface VoiceRecorderProps {
  onTranscribed: (res: TranscriptionResponse) => void;
  onBeforeRecord?: () => void;
  startLabel: string;
  stopLabel: string;
  cancelLabel: string;
}

const MAX_SECONDS = 60;

export function VoiceRecorder({
  onTranscribed,
  onBeforeRecord,
  startLabel,
  stopLabel,
  cancelLabel,
}: VoiceRecorderProps) {
  const [recording, setRecording] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [speechLang, setSpeechLang] = useState<"auto" | "en" | "hi" | "hinglish">("auto");
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const cancelledRef = useRef(false);

  const stopTracks = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  };

  useEffect(() => {
    return () => stopTracks();
  }, []);

  const startRecording = async () => {
    setError(null);
    onBeforeRecord?.();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Microphone recording is not supported in this browser. Please type your message below.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      chunksRef.current = [];
      cancelledRef.current = false;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        stopTracks();
        setRecording(false);
        if (cancelledRef.current) return;
        const blob = new Blob(chunksRef.current, { type: mimeType || "audio/webm" });
        setUploading(true);
        try {
          const ext = (mimeType || "audio/webm").includes("webm") ? "recording.webm" : "recording.wav";
          const res = await api.transcribeAudio(blob, ext, speechLang);
          onTranscribed(res);
        } catch (err) {
          if (err instanceof ApiError) {
            setError(err.message);
          } else {
            setError("Transcription failed. You can type your transaction below.");
          }
        } finally {
          setUploading(false);
        }
      };

      recorder.start();
      setRecording(true);
      setSeconds(0);
      timerRef.current = window.setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= MAX_SECONDS) {
            recorder.stop();
            return MAX_SECONDS;
          }
          return s + 1;
        });
      }, 1000);
    } catch {
      stopTracks();
      setError("Microphone permission denied or unavailable. Please type your transaction below.");
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
  };

  const cancelRecording = () => {
    cancelledRef.current = true;
    stopRecording();
    setRecording(false);
    setSeconds(0);
  };

  return (
    <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          {!recording ? (
            <button
              type="button"
              onClick={startRecording}
              disabled={uploading}
              className="flex items-center gap-2 px-5 py-3 rounded-xl bg-[#14532D] hover:bg-emerald-900 text-white font-semibold text-sm disabled:opacity-50"
            >
              <Mic className="w-5 h-5" />
              <span>{uploading ? "Transcribing..." : startLabel}</span>
            </button>
          ) : (
            <>
              <button
                type="button"
                onClick={stopRecording}
                className="flex items-center gap-2 px-5 py-3 rounded-xl bg-red-600 hover:bg-red-700 text-white font-semibold text-sm animate-pulse"
              >
                <Square className="w-4 h-4" />
                <span>{stopLabel} ({seconds}s / {MAX_SECONDS}s)</span>
              </button>
              <button
                type="button"
                onClick={cancelRecording}
                className="flex items-center gap-1.5 px-4 py-3 rounded-xl border border-stone-300 text-stone-700 hover:bg-stone-100 text-sm font-medium"
              >
                <X className="w-4 h-4" />
                <span>{cancelLabel}</span>
              </button>
            </>
          )}
        </div>
        <select
          value={speechLang}
          onChange={(e) => setSpeechLang(e.target.value as "auto" | "en" | "hi" | "hinglish")}
          aria-label="Speech recognition language"
          className="rounded-lg border border-stone-300 bg-stone-50 px-2.5 py-2 text-xs font-medium text-stone-700"
        >
          <option value="auto">Speech: Auto</option>
          <option value="en">Speech: English</option>
          <option value="hi">Speech: Hindi</option>
          <option value="hinglish">Speech: Hinglish</option>
        </select>
      </div>
      {error && (
        <p className="mt-2 text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
          {error}
        </p>
      )}
    </div>
  );
}
