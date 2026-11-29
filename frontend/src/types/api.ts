export interface ValidationFinding {
  code: string;
  severity: "error" | "clarification" | "warning";
  field: string;
  message: string;
  suggested_action: string;
  blocks_confirmation: boolean;
  requires_acknowledgment: boolean;
  options?: Array<Record<string, unknown>> | null;
}

export interface Product {
  id: number;
  sku: string;
  name: string;
  brand: string | null;
  base_unit: "gram" | "millilitre" | "piece";
  selling_unit_label: string;
  pricing_unit_quantity_base: number;
  unit_price_paise: number;
  current_stock_base: number;
  low_stock_threshold_base: number;
  is_active: boolean;
  aliases: string[];
}

export interface Customer {
  id: number;
  name: string;
  phone: string | null;
  is_active: boolean;
  outstanding_credit_paise: number;
}

export interface CreditEntry {
  id: number;
  customer_id: number;
  sale_id: number | null;
  payment_id: number | null;
  amount_paise: number;
  reason: string;
  created_at: string;
}

export interface CustomerLedger {
  customer: Customer;
  outstanding_credit_paise: number;
  entries: CreditEntry[];
}

export interface SaleItem {
  id: number;
  product_id: number;
  quantity_base: number;
  base_unit?: string;
  product_name_snapshot: string;
  pricing_unit_snapshot_base: number;
  unit_price_snapshot_paise: number;
  line_total_paise: number;
}

export interface Payment {
  id: number;
  sale_id: number | null;
  customer_id: number | null;
  amount_paise: number;
  payment_method: string;
  payment_kind: string;
  verification_status: string;
  created_at: string;
}

export interface Sale {
  id: number;
  customer_id: number | null;
  total_amount_paise: number;
  status: string;
  version: number;
  created_at: string;
  confirmation_metadata: Record<string, unknown> | null;
  items: SaleItem[];
  payments: Payment[];
  effective_paid_paise: number;
  credit_created_paise: number;
}

export interface DailyReport {
  date: string;
  timezone: string;
  gross_sales_paise: number;
  recorded_cash_collections_paise: number;
  recorded_upi_collections_paise: number;
  recorded_card_collections_paise: number;
  credit_created_paise: number;
  credit_adjustments_paise: number;
  credit_repayments_paise: number;
  outstanding_customer_credit_paise: number;
  sale_count: number;
}

export interface SummaryReport {
  gross_sales_paise: number;
  recorded_cash_collections_paise: number;
  recorded_upi_collections_paise: number;
  recorded_card_collections_paise: number;
  total_collections_paise: number;
  credit_created_paise: number;
  credit_adjustments_paise: number;
  credit_repayments_paise: number;
  outstanding_customer_credit_paise: number;
  sale_count: number;
  low_stock_product_count: number;
}

export interface AIStatus {
  ollama_available: boolean;
  ollama_base_url: string;
  required_model: string;
  required_model_available: boolean;
  whisper_installed: boolean;
  whisper_model: string;
  whisper_model_ready: boolean;
  fallback_modes: string[];
}

export interface TranscriptionResponse {
  transcript: string;
  language: string | null;
  language_probability: number | null;
  duration_seconds: number | null;
  processing_latency_ms: number;
  model: string;
  device: string;
}

export interface ConversationMessageResponse {
  session_id: string;
  intent: string;
  conversation_state: string;
  draft_id: number | null;
  draft_version: number | null;
  clarification_question: string | null;
  structured_preview: Record<string, unknown> | null;
  validation_findings: ValidationFinding[];
  suggested_response_text: string;
  requires_explicit_confirmation: boolean;
  available_actions: string[];
  query_result: Record<string, unknown> | null;
  error_details: Record<string, unknown> | null;
}
