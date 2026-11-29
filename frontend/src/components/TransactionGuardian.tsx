import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert } from "lucide-react";
import type { ValidationFinding } from "../types/api";

interface TransactionGuardianProps {
  findings: ValidationFinding[];
  acknowledgedCodes: string[];
  onToggleAck: (code: string) => void;
  title: string;
}

export function TransactionGuardian({
  findings,
  acknowledgedCodes,
  onToggleAck,
  title,
}: TransactionGuardianProps) {
  if (findings.length === 0) {
    return (
      <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 flex items-center gap-2.5 text-emerald-900 text-sm">
        <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0" />
        <div>
          <span className="font-semibold">{title}: </span>
          <span>Verified by deterministic rules. Ready for merchant confirmation.</span>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white border border-stone-200 rounded-xl p-4 space-y-2.5 shadow-sm">
      <h3 className="text-sm font-bold text-stone-800">{title}</h3>
      {findings.map((f, idx) => {
        const isError = f.severity === "error";
        const isClarify = f.severity === "clarification";
        const boxClass = isError
          ? "bg-red-50 border-red-200 text-red-900"
          : isClarify
          ? "bg-amber-50 border-amber-200 text-amber-900"
          : "bg-amber-50/70 border-amber-200 text-amber-900";
        const Icon = isError ? ShieldAlert : isClarify ? HelpCircle : AlertTriangle;

        return (
          <div key={`${f.code}-${idx}`} className={`border rounded-lg p-3 text-xs space-y-1 ${boxClass}`}>
            <div className="flex items-start gap-2">
              <Icon className="w-4 h-4 shrink-0 mt-0.5" />
              <div className="flex-1">
                <div className="font-semibold">
                  [{f.code}] {f.message}
                </div>
                <div className="opacity-80 mt-0.5">{f.suggested_action}</div>
              </div>
            </div>
            {f.requires_acknowledgment && (
              <label className="flex items-center gap-2 pt-1 font-medium cursor-pointer">
                <input
                  type="checkbox"
                  checked={acknowledgedCodes.includes(f.code)}
                  onChange={() => onToggleAck(f.code)}
                  className="rounded border-stone-400"
                />
                <span>I understand and want to proceed</span>
              </label>
            )}
          </div>
        );
      })}
    </div>
  );
}
