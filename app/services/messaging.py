"""Messaging service. Implemented in Phase 9.

AI-ready interface (deterministic logic now, LLM slot later):
    summarize_customer_thread(account_id, customer_id, thread_id)
        -> str
        # Currently: returns the subject + last message preview.
        # Future: LLM summarizes the full thread with action items.
"""
