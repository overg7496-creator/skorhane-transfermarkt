create index if not exists sk_ai_feedback_conversation_idx
  on public.sk_ai_feedback (conversation_id, created_at desc);
