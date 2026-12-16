-- 16 Dec 2026: keep the summary/press-release text so the AI judges more than the headline. Additive and safe for older code.
ALTER TABLE news_events ADD COLUMN IF NOT EXISTS summary text;
