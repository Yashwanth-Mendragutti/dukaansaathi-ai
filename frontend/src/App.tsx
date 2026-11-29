import { useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/AppLayout";
import { useSpeechSynthesis } from "./hooks/useSpeechSynthesis";
import { UILang } from "./i18n/translations";
import { HomePage } from "./pages/HomePage";
import { VoicePage } from "./pages/VoicePage";
import { SalesPage } from "./pages/SalesPage";
import { KhataPage } from "./pages/KhataPage";
import { InventoryPage } from "./pages/InventoryPage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  const [lang, setLang] = useState<UILang>("en");
  const { enabled: ttsEnabled, setEnabled: setTtsEnabled, speak, stop } = useSpeechSynthesis();

  const toggleLang = () => setLang((prev) => (prev === "en" ? "hi" : "en"));

  return (
    <BrowserRouter>
      <AppLayout lang={lang} onToggleLang={toggleLang}>
        <Routes>
          <Route path="/" element={<HomePage lang={lang} />} />
          <Route path="/voice" element={<VoicePage lang={lang} speak={speak} stopSpeech={stop} />} />
          <Route path="/sales" element={<SalesPage lang={lang} />} />
          <Route path="/khata" element={<KhataPage lang={lang} />} />
          <Route path="/inventory" element={<InventoryPage lang={lang} />} />
          <Route
            path="/settings"
            element={
              <SettingsPage
                lang={lang}
                onToggleLang={toggleLang}
                ttsEnabled={ttsEnabled}
                onToggleTts={() => setTtsEnabled(!ttsEnabled)}
              />
            }
          />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  );
}

export default App;
