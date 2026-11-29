import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { AIStatus } from "../types/api";
import { TRANSLATIONS, UILang } from "../i18n/translations";

interface SettingsPageProps {
  lang: UILang;
  onToggleLang: () => void;
  ttsEnabled: boolean;
  onToggleTts: () => void;
}

export function SettingsPage({ lang, onToggleLang, ttsEnabled, onToggleTts }: SettingsPageProps) {
  const t = TRANSLATIONS[lang];
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  const [backendOk, setBackendOk] = useState<boolean | null>(null);

  const check = async () => {
    try {
      await api.health();
      setBackendOk(true);
    } catch {
      setBackendOk(false);
    }
    try {
      setAiStatus(await api.aiStatus());
    } catch {
      setAiStatus(null);
    }
  };

  useEffect(() => {
    check();
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-stone-900">{t.navSettings}</h2>
        <button
          onClick={check}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-stone-300 bg-white text-xs font-medium"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Check Services</span>
        </button>
      </div>

      <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm space-y-2 text-sm">
        <h3 className="font-bold text-stone-800">Local AI & Backend Status</h3>
        <div className="flex justify-between">
          <span>Backend API</span>
          <span className={backendOk ? "text-emerald-700 font-semibold" : "text-red-700 font-semibold"}>
            {backendOk ? "Connected" : "Disconnected"}
          </span>
        </div>
        <div className="flex justify-between">
          <span>Ollama ({aiStatus?.required_model || "qwen2.5:3b"})</span>
          <span className={aiStatus?.ollama_available ? "text-emerald-700 font-semibold" : "text-amber-700 font-semibold"}>
            {aiStatus?.ollama_available ? "Available" : "Unavailable"}
          </span>
        </div>
        <div className="flex justify-between">
          <span>Faster-Whisper ({aiStatus?.whisper_model || "base"})</span>
          <span className={aiStatus?.whisper_model_ready ? "text-emerald-700 font-semibold" : "text-amber-700 font-semibold"}>
            {aiStatus?.whisper_model_ready ? "Ready" : "Not Downloaded"}
          </span>
        </div>
      </div>

      <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm space-y-3 text-sm">
        <h3 className="font-bold text-stone-800">Preferences</h3>
        <div className="flex justify-between items-center">
          <span>Interface Language</span>
          <button onClick={onToggleLang} className="px-3 py-1.5 rounded-lg bg-stone-100 font-medium text-xs">
            {lang === "en" ? "English (Switch to हिन्दी)" : "हिन्दी (Switch to English)"}
          </button>
        </div>
        <div className="flex justify-between items-center">
          <span>Spoken Responses (Browser TTS)</span>
          <button onClick={onToggleTts} className="px-3 py-1.5 rounded-lg bg-stone-100 font-medium text-xs">
            {ttsEnabled ? "Enabled" : "Disabled"}
          </button>
        </div>
      </div>
    </div>
  );
}
