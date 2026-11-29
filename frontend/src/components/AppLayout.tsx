import { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  BookOpen,
  Home,
  Mic,
  Package,
  Receipt,
  Settings,
} from "lucide-react";
import { TRANSLATIONS, UILang } from "../i18n/translations";

interface AppLayoutProps {
  children: ReactNode;
  lang: UILang;
  onToggleLang: () => void;
}

export function AppLayout({ children, lang, onToggleLang }: AppLayoutProps) {
  const t = TRANSLATIONS[lang];
  const navItems = [
    { to: "/", label: t.navHome, icon: Home },
    { to: "/voice", label: t.navVoice, icon: Mic },
    { to: "/sales", label: t.navSales, icon: Receipt },
    { to: "/khata", label: t.navKhata, icon: BookOpen },
    { to: "/inventory", label: t.navInventory, icon: Package },
    { to: "/settings", label: t.navSettings, icon: Settings },
  ];

  return (
    <div className="min-h-screen bg-[#FAF8F5] text-stone-900 flex flex-col md:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col bg-[#14532D] text-white p-4 justify-between shrink-0">
        <div>
          <div className="px-2 py-3 border-b border-emerald-800/60">
            <h1 className="text-xl font-bold tracking-tight">{t.appTitle}</h1>
            <p className="text-xs text-emerald-200 mt-0.5">{t.tagline}</p>
          </div>
          <nav className="mt-4 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                      isActive
                        ? "bg-white text-[#14532D] shadow-sm"
                        : "text-emerald-100 hover:bg-emerald-800/60"
                    }`
                  }
                >
                  <Icon className="w-5 h-5" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>
        <button
          onClick={onToggleLang}
          className="w-full py-2 px-3 rounded-lg bg-emerald-800/70 hover:bg-emerald-800 text-xs font-medium text-emerald-100"
        >
          {lang === "en" ? "Switch to हिन्दी" : "Switch to English"}
        </button>
      </aside>

      {/* Mobile Header */}
      <header className="md:hidden bg-[#14532D] text-white px-4 py-3 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-bold leading-tight">{t.appTitle}</h1>
          <p className="text-[11px] text-emerald-200">{t.tagline}</p>
        </div>
        <button
          onClick={onToggleLang}
          className="px-2.5 py-1 rounded bg-emerald-800 text-xs font-medium"
        >
          {lang === "en" ? "हिन्दी" : "EN"}
        </button>
      </header>

      {/* Main Content */}
      <main className="flex-1 p-4 md:p-6 pb-24 md:pb-6 max-w-5xl w-full mx-auto">
        {children}
      </main>

      {/* Mobile Bottom Navigation */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 bg-white border-t border-stone-200 flex justify-around py-1.5 z-40">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-1 text-[11px] font-medium ${
                  isActive ? "text-[#14532D]" : "text-stone-500"
                }`
              }
            >
              <Icon className="w-5 h-5" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
