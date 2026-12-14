-- Anchorline pilot schema. Idempotent: safe to run twice.
CREATE TABLE IF NOT EXISTS sources (
  id SERIAL PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL,            -- sec | press | newswire | feed | macro
  tier TEXT NOT NULL,
  trust_score DOUBLE PRECISION NOT NULL,
  trades_count INT NOT NULL DEFAULT 0,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS news_events (
  id SERIAL PRIMARY KEY,
  source_id INT REFERENCES sources(id),
  ticker TEXT,
  headline TEXT NOT NULL,
  url TEXT NOT NULL,
  published_at TIMESTAMPTZ,
  seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  raw_hash TEXT UNIQUE NOT NULL,
  story_key TEXT,
  status TEXT NOT NULL DEFAULT 'new',   -- new | filtered | duplicate | judged
  filter_reason TEXT
);
CREATE INDEX IF NOT EXISTS news_events_ticker_idx ON news_events (ticker, published_at);

CREATE TABLE IF NOT EXISTS runs (
  id SERIAL PRIMARY KEY,
  kind TEXT NOT NULL,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ,
  ok BOOLEAN,
  error TEXT,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS decisions (
  id SERIAL PRIMARY KEY,
  event_id INT UNIQUE REFERENCES news_events(id),   -- one event is judged once
  run_id INT REFERENCES runs(id),
  score_total DOUBLE PRECISION,
  score_parts JSONB,
  action TEXT NOT NULL,                 -- buy | skip | sell
  confidence DOUBLE PRECISION,
  reason TEXT,
  source_url TEXT,
  model TEXT,
  gate_result TEXT,                     -- passed | rejected: <why>
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS trades (
  id SERIAL PRIMARY KEY,
  decision_id INT REFERENCES decisions(id),
  ticker TEXT NOT NULL,
  alpaca_order_id TEXT,
  side TEXT NOT NULL DEFAULT 'buy',
  qty DOUBLE PRECISION NOT NULL,
  entry_price DOUBLE PRECISION,
  entry_at TIMESTAMPTZ,
  exit_price DOUBLE PRECISION,
  exit_at TIMESTAMPTZ,
  exit_reason TEXT,
  exit_order_id TEXT,
  pnl_pct DOUBLE PRECISION,
  pnl_usd DOUBLE PRECISION,
  exit_due_date DATE,
  status TEXT NOT NULL DEFAULT 'open',  -- open | closed
  learned BOOLEAN NOT NULL DEFAULT false,
  source_id INT REFERENCES sources(id)
);

CREATE TABLE IF NOT EXISTS positions_snapshot (
  id SERIAL PRIMARY KEY,
  ticker TEXT NOT NULL,
  qty DOUBLE PRECISION,
  market_value DOUBLE PRECISION,
  trading_day_count INT,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rules (
  id SERIAL PRIMARY KEY,
  key TEXT NOT NULL,
  value JSONB NOT NULL,
  changed_by TEXT NOT NULL,
  changed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  source_email_id INT                    -- emails_log.id when changed by email
);
CREATE INDEX IF NOT EXISTS rules_key_idx ON rules (key, id DESC);

CREATE TABLE IF NOT EXISTS emails_log (
  id SERIAL PRIMARY KEY,
  message_id TEXT UNIQUE,
  from_addr TEXT,
  subject TEXT,
  received_at TIMESTAMPTZ,
  auth_result TEXT,
  acted_on BOOLEAN NOT NULL DEFAULT false,
  action_taken TEXT,
  reason TEXT,
  reported BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ai_calls (
  id SERIAL PRIMARY KEY,
  run_id INT,
  purpose TEXT,
  model TEXT,
  key_slot TEXT,                         -- which key (1/2/3), never the key
  input_tokens INT,
  output_tokens INT,
  est_cost_usd DOUBLE PRECISION,
  ok BOOLEAN,
  error TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS daily_reports (
  id SERIAL PRIMARY KEY,
  report_date DATE NOT NULL,
  subject TEXT,
  body TEXT,
  sent_at TIMESTAMPTZ,
  ok BOOLEAN
);

CREATE TABLE IF NOT EXISTS portfolio_snapshots (
  id SERIAL PRIMARY KEY,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  equity DOUBLE PRECISION,
  cash DOUBLE PRECISION,
  positions_value DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS family_shares (
  id SERIAL PRIMARY KEY,
  family_name TEXT UNIQUE NOT NULL,
  share_pct DOUBLE PRECISION NOT NULL    -- ASSUMED equal 1/14 each; case is silent
);

-- Why trust moved: one row per closed trade that moved a source.
CREATE TABLE IF NOT EXISTS source_trust_log (
  id SERIAL PRIMARY KEY,
  source_id INT REFERENCES sources(id),
  trade_id INT REFERENCES trades(id),
  signal INT NOT NULL,
  old_trust DOUBLE PRECISION,
  new_trust DOUBLE PRECISION,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO family_shares (family_name, share_pct)
SELECT 'Family ' || g, 100.0/14 FROM generate_series(1,14) g
ON CONFLICT (family_name) DO NOTHING;
