import type {
  AIStatus,
  ConversationMessageResponse,
  Customer,
  CustomerLedger,
  DailyReport,
  Product,
  Sale,
  SummaryReport,
  TranscriptionResponse,
} from "../types/api";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  errorCode: string;
  details: unknown;

  constructor(status: number, errorCode: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, init);
  const text = await res.text();
  let data: Record<string, unknown> = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { message: text };
  }
  if (!res.ok) {
    throw new ApiError(
      res.status,
      String(data.error_code || "HTTP_ERROR"),
      String(data.message || data.detail || `Request failed with ${res.status}`),
      data.details
    );
  }
  return data as T;
}

export const api = {
  health: () => request<{ status: string; database: string; version: string }>("/api/health"),
  aiStatus: () => request<AIStatus>("/api/v1/ai/status"),
  dailyReport: () => request<DailyReport>("/api/v1/reports/daily"),
  summaryReport: () => request<SummaryReport>("/api/v1/reports/summary"),
  products: () => request<Product[]>("/api/v1/products"),
  lowStock: () => request<Product[]>("/api/v1/inventory/low-stock"),
  customers: () => request<Customer[]>("/api/v1/customers"),
  customerLedger: (id: number) => request<CustomerLedger>(`/api/v1/customers/${id}/ledger`),
  sales: () => request<Sale[]>("/api/v1/sales"),
  saleDetail: (id: number) => request<Sale>(`/api/v1/sales/${id}`),
  transcribeAudio: (blob: Blob, filename = "recording.webm", languageHint?: string) => {
    const form = new FormData();
    form.append("file", blob, filename);
    if (languageHint && languageHint !== "auto") {
      form.append("language_hint", languageHint);
    }
    return request<TranscriptionResponse>("/api/v1/voice/transcribe", {
      method: "POST",
      body: form,
    });
  },
  createConversation: () =>
    request<{ session_id: string; state: string }>("/api/v1/conversations", { method: "POST" }),
  sendMessage: (sessionId: string, transcript: string, originalTranscript?: string) =>
    request<ConversationMessageResponse>(`/api/v1/conversations/${sessionId}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript, original_transcript: originalTranscript }),
    }),
  confirmConversation: (
    sessionId: string,
    expectedDraftVersion: number,
    idempotencyKey: string,
    acknowledgedWarningCodes: string[] = []
  ) =>
    request<ConversationMessageResponse>(`/api/v1/conversations/${sessionId}/confirm`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": idempotencyKey,
      },
      body: JSON.stringify({
        expected_draft_version: expectedDraftVersion,
        confirmed: true,
        acknowledged_warning_codes: acknowledgedWarningCodes,
      }),
    }),
  cancelConversation: (sessionId: string) =>
    request<ConversationMessageResponse>(`/api/v1/conversations/${sessionId}/cancel`, {
      method: "POST",
    }),
};
