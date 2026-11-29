import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Customer, CustomerLedger } from "../types/api";
import { formatDateTime, formatRupees } from "../utils/format";
import { TRANSLATIONS, UILang } from "../i18n/translations";

export function KhataPage({ lang }: { lang: UILang }) {
  const t = TRANSLATIONS[lang];
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [search, setSearch] = useState("");
  const [ledger, setLedger] = useState<CustomerLedger | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.customers().then(setCustomers).finally(() => setLoading(false));
  }, []);

  const openLedger = async (id: number) => {
    const data = await api.customerLedger(id);
    setLedger(data);
  };

  const filtered = customers.filter((c) => c.name.toLowerCase().includes(search.toLowerCase()));

  if (loading) return <div className="text-sm text-stone-500 py-8">{t.loading}</div>;

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-stone-900">{t.navKhata}</h2>
      <input
        type="text"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search customer..."
        className="w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm"
      />
      <div className="grid gap-2">
        {filtered.map((c) => (
          <div
            key={c.id}
            onClick={() => openLedger(c.id)}
            className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm flex justify-between items-center cursor-pointer hover:border-[#14532D]"
          >
            <div>
              <div className="font-bold text-sm">{c.name}</div>
              <div className="text-xs text-stone-500">Customer #{c.id}</div>
            </div>
            <div className={`font-bold text-base ${c.outstanding_credit_paise > 0 ? "text-amber-700" : "text-emerald-700"}`}>
              {formatRupees(c.outstanding_credit_paise)}
            </div>
          </div>
        ))}
      </div>

      {ledger && (
        <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm space-y-2">
          <div className="flex justify-between items-center border-b border-stone-100 pb-2">
            <h3 className="font-bold text-sm">{ledger.customer.name} — Ledger</h3>
            <span className="font-bold text-sm text-amber-700">
              Balance: {formatRupees(ledger.outstanding_credit_paise)}
            </span>
          </div>
          {ledger.entries.length === 0 ? (
            <p className="text-xs text-stone-500">No credit entries.</p>
          ) : (
            <div className="divide-y divide-stone-100 text-xs">
              {ledger.entries.map((e) => (
                <div key={e.id} className="py-2 flex justify-between">
                  <div>
                    <div className="font-medium">{e.reason}</div>
                    <div className="text-stone-500">{formatDateTime(e.created_at)}</div>
                  </div>
                  <div className={`font-bold ${e.amount_paise > 0 ? "text-amber-700" : "text-emerald-700"}`}>
                    {e.amount_paise > 0 ? "+" : ""}
                    {formatRupees(e.amount_paise)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
