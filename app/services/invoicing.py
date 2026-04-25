"""Invoicing service. Implemented in Phase 7.

AI-ready interface (deterministic logic now, LLM slot later):
    draft_invoice_email(account_id, invoice_id)
        -> EmailDraft
        # Currently: fills a Jinja2 template with invoice data.
        # Future: LLM generates a personalized email based on customer relationship.
"""
