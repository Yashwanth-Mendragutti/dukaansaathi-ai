import { useCallback, useState } from "react";

export function useSpeechSynthesis() {
  const [enabled, setEnabled] = useState(true);
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;

  const stop = useCallback(() => {
    if (supported) {
      window.speechSynthesis.cancel();
    }
  }, [supported]);

  const speak = useCallback(
    (text: string, lang: "hi-IN" | "en-IN" = "hi-IN") => {
      if (!supported || !enabled || !text.trim()) return;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = lang;
      const voices = window.speechSynthesis.getVoices();
      const match = voices.find((v) => v.lang.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
      if (match) utter.voice = match;
      window.speechSynthesis.speak(utter);
    },
    [enabled, supported]
  );

  return { enabled, setEnabled, supported, speak, stop };
}
