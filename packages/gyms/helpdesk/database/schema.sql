-- Helpdesk gym schema. Timestamps are ISO-8601 UTC strings (e.g. 2026-01-15T09:00:00Z).

CREATE TABLE organizations (
  id          TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  domain      TEXT,
  plan        TEXT NOT NULL DEFAULT 'standard' CHECK (plan IN ('free', 'standard', 'premium', 'enterprise')),
  created_at  TEXT NOT NULL
);

CREATE TABLE customers (
  id              TEXT PRIMARY KEY,
  name            TEXT NOT NULL,
  email           TEXT NOT NULL UNIQUE,
  phone           TEXT,
  organization_id TEXT REFERENCES organizations(id),
  locale          TEXT NOT NULL DEFAULT 'en-US',
  is_vip          INTEGER NOT NULL DEFAULT 0 CHECK (is_vip IN (0, 1)),
  created_at      TEXT NOT NULL
);
CREATE INDEX idx_customers_name ON customers(name);
CREATE INDEX idx_customers_org ON customers(organization_id);

CREATE TABLE groups (
  id            TEXT PRIMARY KEY,
  name          TEXT NOT NULL UNIQUE,
  description   TEXT,
  is_restricted INTEGER NOT NULL DEFAULT 0 CHECK (is_restricted IN (0, 1))
);

CREATE TABLE support_agents (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  role       TEXT NOT NULL CHECK (role IN ('light_agent', 'tier1_agent', 'tier2_agent', 'admin')),
  is_active  INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at TEXT NOT NULL
);

CREATE TABLE agent_groups (
  agent_id TEXT NOT NULL REFERENCES support_agents(id),
  group_id TEXT NOT NULL REFERENCES groups(id),
  PRIMARY KEY (agent_id, group_id)
);

CREATE TABLE sla_policies (
  priority               TEXT PRIMARY KEY CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
  first_response_minutes INTEGER NOT NULL,
  resolution_minutes     INTEGER NOT NULL
);

CREATE TABLE tickets (
  id          TEXT PRIMARY KEY,
  subject     TEXT NOT NULL,
  description TEXT NOT NULL,
  status      TEXT NOT NULL CHECK (status IN ('new', 'open', 'pending', 'solved', 'closed')),
  priority    TEXT NOT NULL CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
  channel     TEXT NOT NULL DEFAULT 'email' CHECK (channel IN ('email', 'web', 'phone', 'chat', 'api')),
  customer_id TEXT NOT NULL REFERENCES customers(id),
  group_id    TEXT REFERENCES groups(id),
  assignee_id TEXT REFERENCES support_agents(id),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL,
  sla_due_at  TEXT,
  solved_at   TEXT,
  closed_at   TEXT
);
CREATE INDEX idx_tickets_customer ON tickets(customer_id);
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_assignee ON tickets(assignee_id);
CREATE INDEX idx_tickets_group ON tickets(group_id);

CREATE TABLE ticket_comments (
  id          TEXT PRIMARY KEY,
  ticket_id   TEXT NOT NULL REFERENCES tickets(id),
  author_type TEXT NOT NULL CHECK (author_type IN ('agent', 'customer')),
  author_id   TEXT NOT NULL,
  body        TEXT NOT NULL,
  is_public   INTEGER NOT NULL CHECK (is_public IN (0, 1)),
  created_at  TEXT NOT NULL
);
CREATE INDEX idx_comments_ticket ON ticket_comments(ticket_id);

-- Audit trail: every mutation of a ticket writes one row per changed field.
CREATE TABLE ticket_events (
  id         INTEGER PRIMARY KEY,
  ticket_id  TEXT NOT NULL REFERENCES tickets(id),
  actor_id   TEXT NOT NULL,
  event_type TEXT NOT NULL,
  field      TEXT,
  old_value  TEXT,
  new_value  TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_events_ticket ON ticket_events(ticket_id);

CREATE TABLE tags (
  name        TEXT PRIMARY KEY,
  description TEXT
);

CREATE TABLE ticket_tags (
  ticket_id TEXT NOT NULL REFERENCES tickets(id),
  tag       TEXT NOT NULL REFERENCES tags(name),
  PRIMARY KEY (ticket_id, tag)
);

CREATE TABLE kb_categories (
  id   TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE
);

CREATE TABLE kb_articles (
  id          TEXT PRIMARY KEY,
  title       TEXT NOT NULL,
  body        TEXT NOT NULL,
  category_id TEXT NOT NULL REFERENCES kb_categories(id),
  status      TEXT NOT NULL CHECK (status IN ('draft', 'published', 'archived')),
  author_id   TEXT NOT NULL REFERENCES support_agents(id),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE INDEX idx_kb_status ON kb_articles(status);
