from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Sale
from app.schemas.ai import LLMExtractionResult
from app.schemas.conversation import (
    ConversationConfirmRequest,
    ConversationCreateResponse,
    ConversationMessageResponse,
    ConversationStateOut,
)
from app.schemas.drafts import DraftConfirmRequest, DraftOut
from app.services.ai.deterministic_parser import rupees_to_paise
from app.services.ai.entity_resolver import (
    normalize_text,
    resolve_customer_matches,
    resolve_product_matches,
)
from app.services.ai.extraction_service import extract_hybrid
from app.services.ai.llm_provider import LLMProvider
from app.services.ai.transcript_normalizer import normalize_transcript
from app.services.business_query_service import execute_business_query
from app.services.exceptions import DomainError
from app.services.transaction_engine import (
    cancel_draft,
    confirm_draft,
    create_draft,
    get_draft,
    update_draft,
)


@dataclass
class ConversationSession:
    session_id: str
    state: str = "idle"  # idle, clarifying, awaiting_confirmation, committed, cancelled, expired
    active_draft_id: int | None = None
    active_draft_version: int | None = None
    current_intent: str | None = None
    unresolved_fields: list[str] = field(default_factory=list)
    active_clarification_question: str | None = None
    active_clarification_field: str | None = None
    active_clarification_options: list[dict[str, Any]] = field(default_factory=list)
    pending_payment_clarification: dict[str, Any] | None = None
    recent_sale_id: int | None = None
    transcripts: list[dict[str, str]] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ConversationManager:
    def __init__(self):
        self._sessions: dict[str, ConversationSession] = {}

    def create_session(self) -> ConversationCreateResponse:
        settings = get_settings()
        now = datetime.now(timezone.utc)
        sid = str(uuid.uuid4())
        sess = ConversationSession(
            session_id=sid,
            state="idle",
            created_at=now,
            expires_at=now + timedelta(minutes=settings.CONVERSATION_TTL_MINUTES),
        )
        self._sessions[sid] = sess
        return ConversationCreateResponse(
            session_id=sid,
            state=sess.state,
            created_at=sess.created_at,
            expires_at=sess.expires_at,
        )

    def get_session(self, session_id: str) -> ConversationSession:
        sess = self._sessions.get(session_id)
        if sess is None:
            raise DomainError("SESSION_NOT_FOUND", f"Conversation session '{session_id}' not found.", 404)
        if datetime.now(timezone.utc) > sess.expires_at:
            sess.state = "expired"
            raise DomainError("SESSION_EXPIRED", "Conversation session has expired.", 409)
        return sess

    def get_session_state(self, session_id: str) -> ConversationStateOut:
        sess = self.get_session(session_id)
        return ConversationStateOut(
            session_id=sess.session_id,
            state=sess.state,
            active_draft_id=sess.active_draft_id,
            active_draft_version=sess.active_draft_version,
            current_intent=sess.current_intent,
            unresolved_fields=sess.unresolved_fields,
            active_clarification_question=sess.active_clarification_question,
            recent_sale_id=sess.recent_sale_id,
            created_at=sess.created_at,
            expires_at=sess.expires_at,
        )

    def _build_clarification_question(self, draft: DraftOut) -> tuple[str | None, str | None, list[dict[str, Any]]]:
        for f in draft.validation_findings:
            if f.severity == "clarification":
                if f.code == "AMBIGUOUS_PRODUCT" and f.options:
                    names = " ya ".join(o["name"].replace(" oil", "") for o in f.options)
                    return f"Kaunsa product — {names}?", f.field, f.options
                if f.code == "MISSING_PAYMENT_METHOD":
                    amt = (draft.calculated_preview or {}).get("payment_amount_paise", 0)
                    return f"₹{amt / 100:g} cash mile ya UPI se?", f.field, f.options or []
                if f.code == "AMBIGUOUS_CUSTOMER" and f.options:
                    names = " ya ".join(o["name"] for o in f.options)
                    return f"Kaunse customer — {names}?", f.field, f.options
                return f.message, f.field, f.options or []
        return None, None, []

    def _format_draft_response(self, sess: ConversationSession, draft: DraftOut) -> ConversationMessageResponse:
        sess.active_draft_id = draft.id
        sess.active_draft_version = draft.draft_version

        if draft.confirmation_status == "needs_clarification":
            q, field_name, options = self._build_clarification_question(draft)
            sess.state = "clarifying"
            sess.active_clarification_question = q
            sess.active_clarification_field = field_name
            sess.active_clarification_options = options
            sess.unresolved_fields = [f.field for f in draft.validation_findings if f.severity == "clarification"]
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent=sess.current_intent or draft.operation_type.upper(),
                conversation_state=sess.state,
                draft_id=draft.id,
                draft_version=draft.draft_version,
                clarification_question=q,
                structured_preview=draft.calculated_preview,
                validation_findings=draft.validation_findings,
                suggested_response_text=q or "Kripya jaankari clear karein.",
                requires_explicit_confirmation=False,
                available_actions=["clarify", "cancel"],
            )

        if draft.confirmation_status == "blocked":
            sess.state = "idle"
            sess.active_clarification_question = None
            sess.active_clarification_field = None
            err_msg = next(
                (f.message for f in draft.validation_findings if f.severity == "error"),
                "Transaction blocked by validation.",
            )
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent=sess.current_intent or draft.operation_type.upper(),
                conversation_state="blocked",
                draft_id=draft.id,
                draft_version=draft.draft_version,
                structured_preview=draft.calculated_preview,
                validation_findings=draft.validation_findings,
                suggested_response_text=err_msg,
                requires_explicit_confirmation=False,
                available_actions=["edit", "cancel"],
            )

        # Ready for confirmation
        sess.state = "awaiting_confirmation"
        sess.active_clarification_question = None
        sess.active_clarification_field = None
        sess.unresolved_fields = []
        preview = draft.calculated_preview or {}
        if draft.operation_type == "sale":
            total_rs = preview.get("sale_total_paise", 0) / 100
            paid_rs = preview.get("payment_amount_paise", 0) / 100
            credit_rs = preview.get("credit_created_paise", 0) / 100
            summary = f"Total ₹{total_rs:g}, Paid ₹{paid_rs:g}, Udhaar ₹{credit_rs:g}. Confirm karein?"
        elif draft.operation_type == "payment_correction":
            prev_rs = preview.get("previous_paid_paise", 0) / 100
            new_rs = preview.get("new_payment_amount_paise", 0) / 100
            summary = f"Payment ₹{prev_rs:g} se ₹{new_rs:g} update karein? Confirm karein?"
        else:
            amt_rs = preview.get("amount_paise", 0) / 100
            rem_rs = preview.get("new_outstanding_credit_paise", 0) / 100
            summary = f"₹{amt_rs:g} repayment record karein (baaki udhaar ₹{rem_rs:g})? Confirm karein?"

        return ConversationMessageResponse(
            session_id=sess.session_id,
            intent=sess.current_intent or draft.operation_type.upper(),
            conversation_state=sess.state,
            draft_id=draft.id,
            draft_version=draft.draft_version,
            structured_preview=preview,
            validation_findings=draft.validation_findings,
            suggested_response_text=summary,
            requires_explicit_confirmation=True,
            available_actions=["confirm", "cancel", "edit"],
        )

    def _handle_clarification_followup(
        self,
        db: Session,
        sess: ConversationSession,
        transcript: str,
    ) -> ConversationMessageResponse:
        draft = get_draft(db, sess.active_draft_id)  # type: ignore[arg-type]
        payload = dict(draft.structured_payload)
        norm = normalize_transcript(transcript)
        # Strip common Hindi/Hinglish filler words for option matching
        tokens = [t for t in norm.split() if t not in ("wala", "wali", "wale", "mein", "me", "se", "karo", "do", "hai")]
        clean_phrase = " ".join(tokens)
        field_name = sess.active_clarification_field or ""

        if field_name.startswith("items[") and field_name.endswith(".product_query"):
            idx = int(field_name.split("[")[1].split("]")[0])
            items = list(payload.get("items", []))
            if 0 <= idx < len(items):
                matched_id = None
                opts = sess.active_clarification_options
                # Ordinal resolution against displayed options
                if any(w in tokens for w in ("pehla", "first", "1")) and len(opts) >= 1:
                    matched_id = opts[0]["id"]
                elif any(w in tokens for w in ("dusra", "doosra", "second", "2")) and len(opts) >= 2:
                    matched_id = opts[1]["id"]
                else:
                    # Match against options (including Devanagari brand hints)
                    devanagari_map = {"फॉर्च्यून": "fortune", "सफोला": "saffola"}
                    mapped_phrase = devanagari_map.get(clean_phrase, clean_phrase)
                    for opt in opts:
                        opt_name = normalize_transcript(opt["name"])
                        opt_brand = normalize_transcript(opt.get("brand") or "")
                        if mapped_phrase and (
                            mapped_phrase in opt_name
                            or (opt_brand and mapped_phrase == opt_brand)
                            or any(tok in opt_name for tok in mapped_phrase.split() if len(tok) >= 3)
                        ):
                            matched_id = opt["id"]
                            break
                if matched_id is None and clean_phrase:
                    prods = resolve_product_matches(db, clean_phrase)
                    if len(prods) == 1:
                        matched_id = prods[0].id
                if matched_id is not None:
                    item_copy = dict(items[idx])
                    item_copy["product_id"] = matched_id
                    item_copy.pop("product_query", None)
                    items[idx] = item_copy
                    payload["items"] = items
        elif field_name == "payment_method":
            if any(w in norm for w in ("cash", "नकद", "nakad", "nagad")):
                payload["payment_method"] = "cash"
            elif any(w in norm for w in ("upi", "gpay", "phonepe", "paytm")):
                payload["payment_method"] = "upi"
            elif "card" in norm:
                payload["payment_method"] = "card"
        elif field_name == "customer_query":
            custs = resolve_customer_matches(db, clean_phrase or transcript)
            if len(custs) == 1:
                payload["customer_id"] = custs[0].id
                payload.pop("customer_query", None)

        updated = update_draft(db, draft.id, payload)
        return self._format_draft_response(sess, updated)

    def process_message(
        self,
        db: Session,
        session_id: str,
        transcript: str,
        provider: LLMProvider,
        original_transcript: str | None = None,
    ) -> ConversationMessageResponse:
        sess = self.get_session(session_id)
        if not transcript or not transcript.strip():
            raise DomainError("EMPTY_TRANSCRIPT", "Transcript cannot be empty.", 400)

        sess.transcripts.append(
            {
                "original": original_transcript or transcript,
                "edited": transcript,
            }
        )

        # Handle pending incomplete payment clarification (correction vs repayment)
        outcome = None
        if sess.pending_payment_clarification is not None:
            norm_ans = normalize_text(transcript)
            pending = sess.pending_payment_clarification
            if any(w in norm_ans for w in ("correct", "correction", "pichhli", "pehle")):
                sess.pending_payment_clarification = None
                sess.state = "idle"
                sess.active_draft_id = None
                ext = LLMExtractionResult(
                    intent="PAYMENT_CORRECTION",
                    customer_name=pending["customer_name"],
                    payment_amount_rupees=pending["amount_rupees"],
                    payment_method=pending.get("payment_method"),
                )
            elif any(w in norm_ans for w in ("repay", "repayment", "naya", "udhaar")):
                sess.pending_payment_clarification = None
                sess.state = "idle"
                sess.active_draft_id = None
                ext = LLMExtractionResult(
                    intent="REPAYMENT",
                    customer_name=pending["customer_name"],
                    payment_amount_rupees=pending["amount_rupees"],
                    payment_method=pending.get("payment_method"),
                )
            else:
                return ConversationMessageResponse(
                    session_id=sess.session_id,
                    intent="CLARIFICATION_RESPONSE",
                    conversation_state="clarifying",
                    clarification_question=sess.active_clarification_question,
                    suggested_response_text=sess.active_clarification_question or "Correction ya Repayment?",
                    available_actions=["clarify", "cancel"],
                )
        else:
            outcome = extract_hybrid(transcript, provider)
            ext = outcome.extraction

        if ext.intent == "CANCELLATION":
            return self.cancel_session_draft(db, session_id)

        if ext.intent == "CONFIRMATION":
            if sess.state != "awaiting_confirmation" or sess.active_draft_id is None:
                return ConversationMessageResponse(
                    session_id=sess.session_id,
                    intent="CONFIRMATION",
                    conversation_state=sess.state,
                    suggested_response_text="Abhi koi transaction confirmation ke liye ready nahi hai.",
                    requires_explicit_confirmation=False,
                    available_actions=["new_message"],
                )
            res = self.confirm_session_draft(
                db,
                session_id,
                ConversationConfirmRequest(
                    expected_draft_version=sess.active_draft_version or 1,
                    confirmed=True,
                ),
                idempotency_key=f"conv-{sess.session_id}-d{sess.active_draft_id}-v{sess.active_draft_version}",
            )
            return res

        if ext.intent == "BUSINESS_QUERY":
            data, text = execute_business_query(db, ext.query_type, ext.query_target)
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent="BUSINESS_QUERY",
                conversation_state=sess.state,
                draft_id=sess.active_draft_id,
                draft_version=sess.active_draft_version,
                suggested_response_text=text,
                query_result=data,
                available_actions=["new_message"],
            )

        if sess.state == "clarifying" and sess.active_draft_id is not None:
            return self._handle_clarification_followup(db, sess, transcript)

        sess.current_intent = ext.intent

        if outcome is not None and outcome.used_fallback and ext.intent == "UNKNOWN":
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent="UNKNOWN",
                conversation_state=sess.state,
                suggested_response_text="Local AI service abhi available nahi hai. Kripya manual entry use karein.",
                error_details={"ai_error": outcome.ai_error},
                available_actions=["manual_entry"],
            )

        if ext.intent == "BUSINESS_QUERY":
            data, text = execute_business_query(db, ext.query_type, ext.query_target)
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent="BUSINESS_QUERY",
                conversation_state=sess.state,
                suggested_response_text=text,
                query_result=data,
                available_actions=["new_message"],
            )

        if ext.intent in ("QUANTITY_CORRECTION", "CUSTOMER_CORRECTION"):
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent=ext.intent,
                conversation_state=sess.state,
                suggested_response_text=(
                    "Phase 1/2 mein sirf payment amount correction supported hai. "
                    "Quantity ya customer correction ke liye naya bill banayein."
                ),
                error_details={"code": "UNSUPPORTED_CORRECTION_TYPE"},
                available_actions=["new_message"],
            )

        if ext.intent == "SALE":
            if not ext.items and ext.customer_name and ext.payment_amount_rupees is not None:
                amt_rs = ext.payment_amount_rupees
                q = (
                    f"{ext.customer_name} ki pichhli payment ₹{amt_rs:g} karni hai, "
                    f"ya ₹{amt_rs:g} ka naya udhaar repayment record karna hai?"
                )
                sess.state = "clarifying"
                sess.pending_payment_clarification = {
                    "customer_name": ext.customer_name,
                    "amount_rupees": amt_rs,
                    "payment_method": ext.payment_method,
                }
                sess.active_clarification_question = q
                return ConversationMessageResponse(
                    session_id=sess.session_id,
                    intent="CLARIFICATION_RESPONSE",
                    conversation_state="clarifying",
                    clarification_question=q,
                    suggested_response_text=q,
                    available_actions=["clarify", "cancel"],
                )
            if not ext.items:
                return ConversationMessageResponse(
                    session_id=sess.session_id,
                    intent="UNKNOWN",
                    conversation_state=sess.state,
                    suggested_response_text="Kripya product ka naam aur matra (quantity) batayein.",
                    available_actions=["new_message"],
                )
            items_payload = [
                {
                    "product_query": item.spoken_product_name,
                    "quantity": item.quantity,
                    "unit": item.unit,
                }
                for item in ext.items
            ]
            cust_id = None
            cust_query = ext.customer_name
            if cust_query:
                c_matches = resolve_customer_matches(db, cust_query)
                if len(c_matches) == 1:
                    cust_id = c_matches[0].id
                    cust_query = None

            pay_paise = (
                rupees_to_paise(ext.payment_amount_rupees)
                if ext.payment_amount_rupees is not None
                else (0 if ext.remaining_as_credit else None)
            )
            draft = create_draft(
                db,
                "sale",
                {
                    "customer_id": cust_id,
                    "customer_query": cust_query,
                    "items": items_payload,
                    "payment_amount_paise": pay_paise,
                    "payment_method": ext.payment_method,
                    "is_credit_sale": bool(ext.remaining_as_credit),
                },
            )
            return self._format_draft_response(sess, draft)

        if ext.intent == "PAYMENT_CORRECTION":
            target_sale_id = sess.recent_sale_id
            if target_sale_id is None and ext.customer_name:
                c_matches = resolve_customer_matches(db, ext.customer_name)
                if len(c_matches) == 1:
                    sales = list(
                        db.scalars(
                            select(Sale)
                            .where(Sale.customer_id == c_matches[0].id)
                            .order_by(Sale.id.desc())
                        ).all()
                    )
                    if len(sales) == 1:
                        target_sale_id = sales[0].id
                    elif len(sales) > 1:
                        return ConversationMessageResponse(
                            session_id=sess.session_id,
                            intent="PAYMENT_CORRECTION",
                            conversation_state="clarifying",
                            clarification_question=f"{c_matches[0].name} ke {len(sales)} sales mile. Kaunsi sale_id correct karni hai?",
                            suggested_response_text=f"{c_matches[0].name} ke {len(sales)} sales mile. Kaunsi sale_id correct karni hai?",
                            available_actions=["clarify"],
                        )
            if target_sale_id is None:
                return ConversationMessageResponse(
                    session_id=sess.session_id,
                    intent="PAYMENT_CORRECTION",
                    conversation_state=sess.state,
                    suggested_response_text="Correction ke liye sale nahi mili.",
                    error_details={"code": "SALE_NOT_FOUND"},
                )
            new_paise = rupees_to_paise(ext.payment_amount_rupees or 0)
            draft = create_draft(
                db,
                "payment_correction",
                {
                    "sale_id": target_sale_id,
                    "new_payment_amount_paise": new_paise,
                    "payment_method": ext.payment_method,
                    "reason": transcript,
                },
            )
            return self._format_draft_response(sess, draft)

        if ext.intent == "REPAYMENT":
            cust_id = None
            if ext.customer_name:
                c_matches = resolve_customer_matches(db, ext.customer_name)
                if len(c_matches) == 1:
                    cust_id = c_matches[0].id
            if cust_id is None:
                return ConversationMessageResponse(
                    session_id=sess.session_id,
                    intent="REPAYMENT",
                    conversation_state=sess.state,
                    suggested_response_text="Repayment ke liye customer ka naam clear karein.",
                    error_details={"code": "CUSTOMER_NOT_FOUND"},
                )
            amt_paise = rupees_to_paise(ext.payment_amount_rupees or 0)
            draft = create_draft(
                db,
                "repayment",
                {
                    "customer_id": cust_id,
                    "amount_paise": amt_paise,
                    "payment_method": ext.payment_method,
                },
            )
            return self._format_draft_response(sess, draft)

        if sess.state == "awaiting_confirmation" and sess.active_draft_id is not None:
            draft = get_draft(db, sess.active_draft_id)
            return ConversationMessageResponse(
                session_id=sess.session_id,
                intent=ext.intent,
                conversation_state=sess.state,
                draft_id=draft.id,
                draft_version=draft.draft_version,
                structured_preview=draft.calculated_preview,
                validation_findings=draft.validation_findings,
                suggested_response_text="Kripya saaf bolein: 'Haan, confirm karo' ya 'Cancel karo'.",
                requires_explicit_confirmation=True,
                available_actions=["confirm", "cancel"],
            )

        return ConversationMessageResponse(
            session_id=sess.session_id,
            intent=ext.intent,
            conversation_state=sess.state,
            suggested_response_text="Maaf kijiye, main samajh nahi paaya. Kripya dobara bolein.",
            available_actions=["new_message"],
        )

    def confirm_session_draft(
        self,
        db: Session,
        session_id: str,
        req: ConversationConfirmRequest,
        idempotency_key: str,
    ) -> ConversationMessageResponse:
        sess = self.get_session(session_id)
        if sess.active_draft_id is None:
            raise DomainError("NO_ACTIVE_DRAFT", "No active draft in this conversation.", 409)
        if sess.state != "awaiting_confirmation":
            raise DomainError(
                "NOT_AWAITING_CONFIRMATION",
                f"Conversation is in state '{sess.state}', not awaiting confirmation.",
                409,
            )
        result = confirm_draft(
            db,
            sess.active_draft_id,
            DraftConfirmRequest(
                expected_draft_version=req.expected_draft_version,
                confirmed=req.confirmed,
                acknowledged_warning_codes=req.acknowledged_warning_codes,
            ),
            idempotency_key=idempotency_key,
        )
        sess.state = "committed"
        if result.get("sale_id"):
            sess.recent_sale_id = result["sale_id"]
        return ConversationMessageResponse(
            session_id=sess.session_id,
            intent="CONFIRMATION",
            conversation_state="committed",
            draft_id=sess.active_draft_id,
            draft_version=sess.active_draft_version,
            structured_preview=result,
            suggested_response_text="Transaction safely save ho gaya hai.",
            requires_explicit_confirmation=False,
            available_actions=["new_message"],
        )

    def cancel_session_draft(self, db: Session, session_id: str) -> ConversationMessageResponse:
        sess = self.get_session(session_id)
        if sess.active_draft_id is not None:
            cancel_draft(db, sess.active_draft_id)
        sess.state = "cancelled"
        sess.active_clarification_question = None
        sess.active_clarification_field = None
        return ConversationMessageResponse(
            session_id=sess.session_id,
            intent="CANCELLATION",
            conversation_state="cancelled",
            draft_id=sess.active_draft_id,
            suggested_response_text="Transaction cancel kar diya gaya hai.",
            requires_explicit_confirmation=False,
            available_actions=["new_message"],
        )


conversation_manager = ConversationManager()
