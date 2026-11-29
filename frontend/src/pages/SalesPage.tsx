import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Sale } from "../types/api";
import { formatDateTime, formatRupees, formatStock } from "../utils/format";
import { TRANSLATIONS, UILang } from "../i18n/translations";

export function SalesPage({ lang }: { lang: UILang }) {
  const t = TRANSLATIONS[lang];
  const [sales, setSales] = useState<Sale[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Sale | null>(null);

  useEffect(() => {
    api.sales().then(setSales).finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-stone-500 py-8">{t.loading}</div>;

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-stone-900">{t.navSales}</h2>
      {sales.length === 0 ? (
        <div className="bg-white border border-stone-200 rounded-xl p-6 text-sm text-stone-500">
          No sales recorded yet.
        </div>
      ) : (
        <div className="space-y-2">
          {sales.map((s) => (
            <div
              key={s.id}
              onClick={() => setSelected(selected?.id === s.id ? null : s)}
              className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm cursor-pointer hover:border-[#14532D]"
            >
              <div className="flex justify-between items-center">
                <div>
                  <div className="font-bold text-sm">Sale #{s.id}</div>
                  <div className="text-xs text-stone-500">{formatDateTime(s.created_at)}</div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-base">{formatRupees(s.total_amount_paise)}</div>
                  <div className="text-xs text-stone-600">
                    Paid: {formatRupees(s.effective_paid_paise)} · Credit: {formatRupees(s.credit_created_paise)}
                  </div>
                </div>
              </div>
              {selected?.id === s.id && (
                <div className="mt-3 pt-3 border-t border-stone-100 text-xs space-y-2">
                  <div className="font-semibold text-stone-700">Items:</div>
                  {s.items.map((it) => (
                    <div key={it.id} className="flex justify-between">
                      <span>
                        {it.product_name_snapshot} ({formatStock(it.quantity_base, it.base_unit || "piece")})
                      </span>
                      <span>{formatRupees(it.line_total_paise)}</span>
                    </div>
                  ))}
                  <div className="font-semibold text-stone-700 pt-1">Payments:</div>
                  {s.payments.map((p) => (
                    <div key={p.id} className="flex justify-between text-stone-600">
                      <span>
                        {p.payment_kind} ({p.payment_method}) — {p.verification_status}
                      </span>
                      <span>{formatRupees(p.amount_paise)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
