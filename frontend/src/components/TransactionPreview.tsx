import { Check, X } from "lucide-react";
import { formatRupees, formatStock } from "../utils/format";

interface TransactionPreviewProps {
  intent: string;
  preview: Record<string, unknown>;
  requiresConfirmation: boolean;
  canConfirm: boolean;
  confirming: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  confirmLabel: string;
  cancelLabel: string;
  title: string;
}

export function TransactionPreview({
  intent,
  preview,
  requiresConfirmation,
  canConfirm,
  confirming,
  onConfirm,
  onCancel,
  confirmLabel,
  cancelLabel,
  title,
}: TransactionPreviewProps) {
  const items = (preview.items as Array<Record<string, unknown>>) || [];

  return (
    <div className="bg-white border border-stone-200 rounded-xl p-4 shadow-sm space-y-3">
      <div className="flex items-center justify-between border-b border-stone-100 pb-2">
        <h3 className="text-sm font-bold text-stone-800">{title}</h3>
        <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-stone-100 text-stone-700">
          {intent}
        </span>
      </div>

      {intent === "SALE" && (
        <div className="space-y-2 text-sm">
          {Boolean(preview.customer_name) && (
            <div className="flex justify-between text-stone-600">
              <span>Customer</span>
              <span className="font-semibold text-stone-900">{String(preview.customer_name)}</span>
            </div>
          )}
          <div className="divide-y divide-stone-100 border-y border-stone-100 py-1">
            {items.map((it, idx) => (
              <div key={idx} className="py-1.5 flex justify-between">
                <div>
                  <span className="font-medium text-stone-900">{String(it.product_name)}</span>
                  <span className="text-xs text-stone-500 ml-2">
                    {formatStock(Number(it.quantity_base || 0), String(it.base_unit || "piece"))}
                  </span>
                </div>
                <span className="font-semibold">{formatRupees(Number(it.line_total_paise || 0))}</span>
              </div>
            ))}
          </div>
          <div className="flex justify-between font-bold text-base pt-1">
            <span>Total</span>
            <span>{formatRupees(Number(preview.sale_total_paise || 0))}</span>
          </div>
          <div className="flex justify-between text-stone-700">
            <span>Paid ({String(preview.payment_method || "unspecified")})</span>
            <span className="font-semibold">{formatRupees(Number(preview.payment_amount_paise || 0))}</span>
          </div>
          <div className="flex justify-between text-amber-800 font-semibold">
            <span>Remaining Credit (Udhaar)</span>
            <span>{formatRupees(Number(preview.credit_created_paise || 0))}</span>
          </div>
        </div>
      )}

      {intent === "PAYMENT_CORRECTION" && (
        <div className="space-y-1.5 text-sm">
          <div className="flex justify-between">
            <span>Original Sale</span>
            <span className="font-semibold">#{String(preview.sale_id)}</span>
          </div>
          <div className="flex justify-between">
            <span>Previous Paid</span>
            <span>{formatRupees(Number(preview.previous_paid_paise || 0))}</span>
          </div>
          <div className="flex justify-between font-bold text-emerald-800">
            <span>Corrected Payment</span>
            <span>{formatRupees(Number(preview.new_payment_amount_paise || 0))}</span>
          </div>
          <div className="flex justify-between text-stone-600">
            <span>Additional Paid</span>
            <span>{formatRupees(Number(preview.payment_delta_paise || 0))}</span>
          </div>
        </div>
      )}

      {intent === "REPAYMENT" && (
        <div className="space-y-1.5 text-sm">
          <div className="flex justify-between">
            <span>Customer</span>
            <span className="font-semibold">{String(preview.customer_name || "")}</span>
          </div>
          <div className="flex justify-between">
            <span>Previous Credit</span>
            <span>{formatRupees(Number(preview.previous_outstanding_credit_paise || 0))}</span>
          </div>
          <div className="flex justify-between font-bold text-emerald-800">
            <span>Repayment ({String(preview.payment_method || "cash")})</span>
            <span>{formatRupees(Number(preview.amount_paise || 0))}</span>
          </div>
          <div className="flex justify-between">
            <span>Remaining Credit</span>
            <span className="font-semibold">{formatRupees(Number(preview.new_outstanding_credit_paise || 0))}</span>
          </div>
        </div>
      )}

      {requiresConfirmation && (
        <div className="flex flex-wrap gap-2 pt-2">
          <button
            type="button"
            onClick={onConfirm}
            disabled={!canConfirm || confirming}
            className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold text-sm disabled:opacity-50"
          >
            <Check className="w-4 h-4" />
            <span>{confirming ? "Saving..." : confirmLabel}</span>
          </button>
          <button
            type="button"
            onClick={onCancel}
            disabled={confirming}
            className="flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl border border-stone-300 text-stone-700 hover:bg-stone-100 text-sm font-medium"
          >
            <X className="w-4 h-4" />
            <span>{cancelLabel}</span>
          </button>
        </div>
      )}
    </div>
  );
}
