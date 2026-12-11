-- Faulty Notes fixture gym. Timestamps are ISO-8601 UTC strings (e.g. 2026-03-01T12:00:00Z).

CREATE TABLE users (
  id    TEXT PRIMARY KEY,
  name  TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  role  TEXT NOT NULL CHECK (role IN ('editor', 'viewer'))
);

CREATE TABLE notes (
  id         TEXT PRIMARY KEY,
  title      TEXT NOT NULL,
  body       TEXT NOT NULL DEFAULT '',
  status     TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'archived')),
  pinned     INTEGER NOT NULL DEFAULT 0 CHECK (pinned IN (0, 1)),
  owner_id   TEXT NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_notes_status ON notes(status);
CREATE INDEX idx_notes_owner ON notes(owner_id);

-- Append-only activity log. It deliberately has no primary key (the platform must diff such tables
-- by whole-row identity) and no foreign key on note_id (the log outlives deleted notes).
CREATE TABLE note_log (
  note_id  TEXT NOT NULL,
  actor_id TEXT NOT NULL REFERENCES users(id),
  action   TEXT NOT NULL,
  at       TEXT NOT NULL
);
