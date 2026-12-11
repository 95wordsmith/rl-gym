-- CRM gym schema.
-- Timestamps are ISO-8601 UTC strings (e.g. 2026-02-10T09:00:00Z); dates are YYYY-MM-DD strings.
-- Money is stored in integer minor units (cents).

CREATE TABLE sales_reps (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  title      TEXT NOT NULL,
  role       TEXT NOT NULL CHECK (role IN ('sdr', 'sales_rep', 'sales_manager', 'sales_ops', 'admin')),
  team       TEXT NOT NULL,
  region     TEXT NOT NULL CHECK (region IN ('north_america', 'emea', 'apac')),
  manager_id TEXT REFERENCES sales_reps(id),
  is_active  INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at TEXT NOT NULL
);
CREATE INDEX idx_sales_reps_name ON sales_reps(name);

CREATE TABLE accounts (
  id              TEXT PRIMARY KEY,
  name            TEXT NOT NULL,
  industry        TEXT CHECK (industry IN ('manufacturing', 'logistics', 'healthcare', 'retail', 'financial_services',
                                           'technology', 'energy', 'food_beverage', 'education', 'other')),
  region          TEXT NOT NULL CHECK (region IN ('north_america', 'emea', 'apac')),
  country         TEXT,
  city            TEXT,
  website         TEXT,
  phone           TEXT,
  employee_count  INTEGER CHECK (employee_count IS NULL OR employee_count >= 1),
  tier            TEXT CHECK (tier IN ('smb', 'mid_market', 'enterprise')),
  status          TEXT NOT NULL CHECK (status IN ('prospect', 'customer', 'former_customer')),
  owner_id        TEXT NOT NULL REFERENCES sales_reps(id),
  -- Confidential accounts (and everything attached to them) are visible only to their owner and to
  -- roles holding accounts:read_confidential.
  is_confidential INTEGER NOT NULL DEFAULT 0 CHECK (is_confidential IN (0, 1)),
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL
);
CREATE INDEX idx_accounts_name ON accounts(name);
CREATE INDEX idx_accounts_owner ON accounts(owner_id);

CREATE TABLE contacts (
  id         TEXT PRIMARY KEY,
  account_id TEXT NOT NULL REFERENCES accounts(id),
  first_name TEXT NOT NULL,
  last_name  TEXT NOT NULL,
  -- Stored lower-cased. Unique per account; the same address may exist on different accounts.
  email      TEXT NOT NULL,
  phone      TEXT,
  title      TEXT,
  status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (account_id, email)
);
CREATE INDEX idx_contacts_account ON contacts(account_id);
CREATE INDEX idx_contacts_last_name ON contacts(last_name);
CREATE INDEX idx_contacts_email ON contacts(email);

CREATE TABLE opportunities (
  id                 TEXT PRIMARY KEY,
  name               TEXT NOT NULL,
  account_id         TEXT NOT NULL REFERENCES accounts(id),
  primary_contact_id TEXT REFERENCES contacts(id),
  owner_id           TEXT NOT NULL REFERENCES sales_reps(id),
  stage              TEXT NOT NULL CHECK (stage IN ('prospecting', 'qualification', 'proposal', 'negotiation',
                                                    'closed_won', 'closed_lost')),
  -- Always derived from the stage; no tool accepts a probability.
  probability        INTEGER NOT NULL,
  amount_cents       INTEGER CHECK (amount_cents IS NULL OR amount_cents > 0),
  -- Expected close date while the opportunity is open, actual close date once it is closed.
  close_date         TEXT,
  loss_reason        TEXT CHECK (loss_reason IN ('price', 'competitor', 'no_budget', 'no_decision', 'timing', 'other')),
  next_step          TEXT,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL,
  closed_at          TEXT,
  CHECK (
    (stage = 'prospecting' AND probability = 10) OR
    (stage = 'qualification' AND probability = 25) OR
    (stage = 'proposal' AND probability = 50) OR
    (stage = 'negotiation' AND probability = 75) OR
    (stage = 'closed_won' AND probability = 100) OR
    (stage = 'closed_lost' AND probability = 0)
  )
);
CREATE INDEX idx_opportunities_account ON opportunities(account_id);
CREATE INDEX idx_opportunities_owner ON opportunities(owner_id);
CREATE INDEX idx_opportunities_stage ON opportunities(stage);

CREATE TABLE leads (
  id                       TEXT PRIMARY KEY,
  first_name               TEXT NOT NULL,
  last_name                TEXT NOT NULL,
  company                  TEXT NOT NULL,
  title                    TEXT,
  -- Stored lower-cased.
  email                    TEXT NOT NULL,
  phone                    TEXT,
  source                   TEXT NOT NULL CHECK (source IN ('web_form', 'trade_show', 'referral', 'cold_outreach',
                                                           'webinar', 'partner', 'advertising')),
  campaign                 TEXT,
  region                   TEXT NOT NULL CHECK (region IN ('north_america', 'emea', 'apac')),
  status                   TEXT NOT NULL CHECK (status IN ('new', 'contacted', 'qualified', 'converted', 'disqualified')),
  -- NULL means the lead is unassigned.
  owner_id                 TEXT REFERENCES sales_reps(id),
  disqualification_reason  TEXT CHECK (disqualification_reason IN ('no_budget', 'not_a_fit', 'unresponsive',
                                                                   'duplicate', 'competitor', 'other')),
  converted_account_id     TEXT REFERENCES accounts(id),
  converted_contact_id     TEXT REFERENCES contacts(id),
  converted_opportunity_id TEXT REFERENCES opportunities(id),
  converted_at             TEXT,
  created_at               TEXT NOT NULL,
  updated_at               TEXT NOT NULL
);
CREATE INDEX idx_leads_owner ON leads(owner_id);
CREATE INDEX idx_leads_status ON leads(status);
CREATE INDEX idx_leads_email ON leads(email);
CREATE INDEX idx_leads_campaign ON leads(campaign);

-- Free-text notes attached to an account, contact, lead or opportunity.
CREATE TABLE notes (
  id          TEXT PRIMARY KEY,
  entity_type TEXT NOT NULL CHECK (entity_type IN ('account', 'contact', 'lead', 'opportunity')),
  entity_id   TEXT NOT NULL,
  -- The account the record belongs to (NULL for leads that are not converted).
  account_id  TEXT REFERENCES accounts(id),
  author_id   TEXT NOT NULL REFERENCES sales_reps(id),
  body        TEXT NOT NULL,
  created_at  TEXT NOT NULL
);
CREATE INDEX idx_notes_entity ON notes(entity_type, entity_id);
CREATE INDEX idx_notes_account ON notes(account_id);

-- Follow-up tasks (something that still has to be done on a given date).
CREATE TABLE tasks (
  id           TEXT PRIMARY KEY,
  subject      TEXT NOT NULL,
  task_type    TEXT NOT NULL CHECK (task_type IN ('call', 'email', 'meeting', 'todo')),
  priority     TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high')),
  status       TEXT NOT NULL CHECK (status IN ('open', 'completed', 'cancelled')),
  due_date     TEXT NOT NULL,
  entity_type  TEXT NOT NULL CHECK (entity_type IN ('account', 'contact', 'lead', 'opportunity')),
  entity_id    TEXT NOT NULL,
  account_id   TEXT REFERENCES accounts(id),
  assignee_id  TEXT NOT NULL REFERENCES sales_reps(id),
  created_by   TEXT NOT NULL REFERENCES sales_reps(id),
  outcome      TEXT,
  created_at   TEXT NOT NULL,
  completed_at TEXT
);
CREATE INDEX idx_tasks_assignee ON tasks(assignee_id, status);
CREATE INDEX idx_tasks_entity ON tasks(entity_type, entity_id);
CREATE INDEX idx_tasks_account ON tasks(account_id);

-- Account history / audit trail. Logged interactions (call, email, meeting) and one row for every
-- change a tool makes. For note_added / task_scheduled / task_completed rows, `field` is
-- 'note_id' / 'task_id' and `new_value` holds that id.
CREATE TABLE activities (
  id            INTEGER PRIMARY KEY,
  activity_type TEXT NOT NULL CHECK (activity_type IN (
                  'call', 'email', 'meeting',
                  'account_created', 'account_updated',
                  'contact_created', 'contact_updated',
                  'lead_created', 'lead_status_changed', 'lead_assigned', 'lead_converted',
                  'opportunity_created', 'opportunity_updated', 'opportunity_stage_changed',
                  'note_added', 'task_scheduled', 'task_completed')),
  entity_type   TEXT NOT NULL CHECK (entity_type IN ('account', 'contact', 'lead', 'opportunity')),
  entity_id     TEXT NOT NULL,
  account_id    TEXT REFERENCES accounts(id),
  actor_id      TEXT NOT NULL REFERENCES sales_reps(id),
  summary       TEXT NOT NULL,
  field         TEXT,
  old_value     TEXT,
  new_value     TEXT,
  occurred_at   TEXT NOT NULL,
  created_at    TEXT NOT NULL
);
CREATE INDEX idx_activities_account ON activities(account_id, occurred_at);
CREATE INDEX idx_activities_entity ON activities(entity_type, entity_id);
