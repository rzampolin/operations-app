"""Scheduling service. Implemented in Phase 8.

AI-ready interface (deterministic logic now, LLM slot later):
    propose_meeting_times(account_id, customer_id, duration_minutes, date_range)
        -> list[TimeSlot]
        # Currently: finds free slots from Google Calendar respecting working hours.
        # Future: LLM picks optimal times based on customer preferences and history.
"""
