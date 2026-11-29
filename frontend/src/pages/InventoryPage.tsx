import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Product } from "../types/api";
import { formatRupees, formatStock } from "../utils/format";
import { TRANSLATIONS, UILang } from "../i18n/translations";

export function InventoryPage({ lang }: { lang: UILang }) {
  const t = TRANSLATIONS[lang];
  const [products, setProducts] = useState<Product[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.products().then(setProducts).finally(() => setLoading(false));
  }, []);

  const filtered = products.filter(
    (p) =>
      p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.aliases.some((a) => a.toLowerCase().includes(search.toLowerCase()))
  );

  if (loading) return <div className="text-sm text-stone-500 py-8">{t.loading}</div>;

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-stone-900">{t.navInventory}</h2>
      <input
        type="text"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search product or alias (e.g. chawal, tel)..."
        className="w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm"
      />
      <div className="grid gap-2">
        {filtered.map((p) => {
          const isLow = p.current_stock_base <= p.low_stock_threshold_base;
          return (
            <div key={p.id} className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm flex justify-between items-center">
              <div>
                <div className="font-bold text-sm">{p.name}</div>
                <div className="text-xs text-stone-500">
                  {formatRupees(p.unit_price_paise)} / {p.selling_unit_label}
                </div>
              </div>
              <div className="text-right">
                <div className={`font-bold text-sm ${isLow ? "text-amber-700" : "text-stone-900"}`}>
                  {formatStock(p.current_stock_base, p.base_unit)}
                </div>
                {isLow && <span className="text-[11px] text-amber-700 font-semibold">Low Stock</span>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
