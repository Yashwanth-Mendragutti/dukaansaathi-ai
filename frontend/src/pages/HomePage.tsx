import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Mic, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { AIStatus, DailyReport, Product, Sale } from "../types/api";
import { formatDateTime, formatRupees, formatStock } from "../utils/format";
import { TRANSLATIONS, UILang } from "../i18n/translations";

export function HomePage({ lang }: { lang: UILang }) {
  const t = TRANSLATIONS[lang];
  const [report, setReport] = useState<DailyReport | null>(null);
  const [lowStock, setLowStock] = useState<Product[]>([]);
  const [sales, setSales] = useState<Sale[]>([]);
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [rep, low, sl, ai] = await Promise.all([
        api.dailyReport(),
        api.lowStock(),
        api.sales(),
        api.aiStatus(),
      ]);
      setReport(rep);
      setLowStock(low);
      setSales(sl.slice(0, 5));
      setAiStatus(ai);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <div className="text-sm text-stone-500 py-8">{t.loading}</div>;
  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800 space-y-2">
        <div>{error}</div>
        <button onClick={load} className="px-3 py-1.5 rounded bg-red-700 text-white text-xs font-medium">
          {t.retry}
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-stone-900">{t.navHome}</h2>
          <p className="text-xs text-stone-500">
            AI:{" "}
            {aiStatus?.ollama_available && aiStatus?.required_model_available
              ? `Ollama (${aiStatus.required_model}) Ready`
              : aiStatus?.ollama_available
              ? `Ollama Connected (${aiStatus.required_model} Not Downloaded)`
              : "Ollama Unavailable (Fallback Active)"}
            {" · "}
            Whisper: {aiStatus?.whisper_model_ready ? "Ready" : "Not Downloaded"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={load}
            className="p-2 rounded-lg border border-stone-200 bg-white hover:bg-stone-50 text-stone-600"
            title="Refresh"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
          <Link
            to="/voice"
            className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#14532D] hover:bg-emerald-900 text-white text-sm font-semibold shadow-sm"
          >
            <Mic className="w-4 h-4" />
            <span>{t.startRecording}</span>
          </Link>
        </div>
      </div>

      {/* Metrics Grid */}
      {report && (
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-3">
          <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-stone-500 font-medium">{t.grossSales}</div>
            <div className="text-2xl font-bold text-stone-900 mt-1">{formatRupees(report.gross_sales_paise)}</div>
          </div>
          <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-stone-500 font-medium">{t.cashCollections}</div>
            <div className="text-2xl font-bold text-emerald-800 mt-1">{formatRupees(report.recorded_cash_collections_paise)}</div>
          </div>
          <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-stone-500 font-medium">{t.upiCollections}</div>
            <div className="text-2xl font-bold text-stone-900 mt-1">{formatRupees(report.recorded_upi_collections_paise)}</div>
          </div>
          <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-stone-500 font-medium">{t.outstandingCredit}</div>
            <div className="text-2xl font-bold text-amber-700 mt-1">{formatRupees(report.outstanding_customer_credit_paise)}</div>
          </div>
          <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-stone-500 font-medium">{t.saleCount}</div>
            <div className="text-2xl font-bold text-stone-900 mt-1">{report.sale_count}</div>
          </div>
          <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
            <div className="text-xs text-stone-500 font-medium">{t.lowStock}</div>
            <div className="text-2xl font-bold text-stone-900 mt-1">{lowStock.length}</div>
          </div>
        </div>
      )}

      {/* Low Stock Alerts */}
      {lowStock.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 space-y-2">
          <div className="flex items-center gap-2 text-amber-900 font-semibold text-sm">
            <AlertTriangle className="w-4 h-4" />
            <span>Low Stock Alerts</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {lowStock.map((p) => (
              <span key={p.id} className="text-xs bg-white border border-amber-200 px-2.5 py-1 rounded-lg text-amber-900">
                {p.name}: {formatStock(p.current_stock_base, p.base_unit)}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Recent Sales */}
      <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-stone-800">Recent Sales</h3>
          <Link to="/sales" className="text-xs font-semibold text-[#14532D] hover:underline">
            View all
          </Link>
        </div>
        {sales.length === 0 ? (
          <p className="text-xs text-stone-500 py-2">No sales recorded yet.</p>
        ) : (
          <div className="divide-y divide-stone-100">
            {sales.map((s) => (
              <div key={s.id} className="py-2.5 flex items-center justify-between text-sm">
                <div>
                  <span className="font-semibold">Sale #{s.id}</span>
                  <span className="text-xs text-stone-500 ml-2">{formatDateTime(s.created_at)}</span>
                </div>
                <div className="text-right">
                  <div className="font-bold">{formatRupees(s.total_amount_paise)}</div>
                  <div className="text-[11px] text-stone-500">
                    Paid {formatRupees(s.effective_paid_paise)} · Credit {formatRupees(s.credit_created_paise)}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
