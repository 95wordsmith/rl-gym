-- Messaging & Collaboration gym schema. Timestamps are ISO-8601 UTC strings (e.g. 2026-02-10T09:00:00Z).

CREATE TABLE workspaces (
  id          TEXT PRIMARY KEY,
  name        TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  created_at  TEXT NOT NULL
);

-- One account per person. `role` is the account-wide role (admin / member / guest).
CREATE TABLE users (
  id             TEXT PRIMARY KEY,
  name           TEXT NOT NULL,
  handle         TEXT NOT NULL UNIQUE,
  email          TEXT NOT NULL UNIQUE,
  title          TEXT NOT NULL,
  team           TEXT NOT NULL,
  company        TEXT NOT NULL,
  role           TEXT NOT NULL CHECK (role IN ('admin', 'member', 'guest')),
  timezone       TEXT NOT NULL DEFAULT 'UTC',
  status_text    TEXT NOT NULL DEFAULT '',
  is_bot         INTEGER NOT NULL DEFAULT 0 CHECK (is_bot IN (0, 1)),
  is_active      INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  deactivated_at TEXT,
  created_at     TEXT NOT NULL
);
CREATE INDEX idx_users_name ON users(name);

CREATE TABLE workspace_members (
  workspace_id TEXT NOT NULL REFERENCES workspaces(id),
  user_id      TEXT NOT NULL REFERENCES users(id),
  joined_at    TEXT NOT NULL,
  PRIMARY KEY (workspace_id, user_id)
);
CREATE INDEX idx_workspace_members_user ON workspace_members(user_id);

-- Channel names are lowercase-hyphenated and unique per workspace (archived channels keep their name).
CREATE TABLE channels (
  id           TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id),
  name         TEXT NOT NULL CHECK (
                 length(name) BETWEEN 1 AND 80
                 AND name NOT GLOB '*[^a-z0-9-]*'
                 AND name NOT GLOB '-*'
                 AND name NOT GLOB '*-'
                 AND name NOT GLOB '*--*'
               ),
  topic        TEXT NOT NULL DEFAULT '',
  purpose      TEXT NOT NULL DEFAULT '',
  is_private   INTEGER NOT NULL DEFAULT 0 CHECK (is_private IN (0, 1)),
  is_archived  INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
  archived_at  TEXT,
  created_by   TEXT NOT NULL REFERENCES users(id),
  created_at   TEXT NOT NULL,
  updated_at   TEXT NOT NULL,
  UNIQUE (workspace_id, name),
  CHECK ((is_archived = 1) = (archived_at IS NOT NULL))
);

-- Channel memberships. `is_admin` marks channel admins (may rename, archive, remove members).
CREATE TABLE channel_members (
  channel_id TEXT NOT NULL REFERENCES channels(id),
  user_id    TEXT NOT NULL REFERENCES users(id),
  is_admin   INTEGER NOT NULL DEFAULT 0 CHECK (is_admin IN (0, 1)),
  joined_at  TEXT NOT NULL,
  PRIMARY KEY (channel_id, user_id)
);
CREATE INDEX idx_channel_members_user ON channel_members(user_id);

-- Channel messages. A reply carries the id of the top-level message that started its thread.
CREATE TABLE messages (
  id             TEXT PRIMARY KEY,
  channel_id     TEXT NOT NULL REFERENCES channels(id),
  user_id        TEXT NOT NULL REFERENCES users(id),
  text           TEXT NOT NULL CHECK (length(text) > 0),
  thread_root_id TEXT REFERENCES messages(id),
  created_at     TEXT NOT NULL,
  CHECK (thread_root_id IS NULL OR thread_root_id <> id)
);
CREATE INDEX idx_messages_channel ON messages(channel_id, created_at);
CREATE INDEX idx_messages_thread ON messages(thread_root_id);
CREATE INDEX idx_messages_user ON messages(user_id);

CREATE TABLE reactions (
  message_id TEXT NOT NULL REFERENCES messages(id),
  user_id    TEXT NOT NULL REFERENCES users(id),
  emoji      TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (message_id, user_id, emoji)
);

-- Direct messages are scoped to one workspace; both people must belong to it.
CREATE TABLE direct_messages (
  id           TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id),
  sender_id    TEXT NOT NULL REFERENCES users(id),
  recipient_id TEXT NOT NULL REFERENCES users(id),
  text         TEXT NOT NULL CHECK (length(text) > 0),
  created_at   TEXT NOT NULL,
  CHECK (sender_id <> recipient_id)
);
CREATE INDEX idx_dm_sender ON direct_messages(sender_id, created_at);
CREATE INDEX idx_dm_recipient ON direct_messages(recipient_id, created_at);

-- Audit trail of channel administration and membership changes.
CREATE TABLE channel_events (
  id             INTEGER PRIMARY KEY,
  channel_id     TEXT NOT NULL REFERENCES channels(id),
  actor_id       TEXT NOT NULL REFERENCES users(id),
  event_type     TEXT NOT NULL CHECK (event_type IN (
                   'channel_created', 'channel_renamed', 'topic_changed', 'purpose_changed',
                   'channel_archived', 'channel_unarchived',
                   'member_joined', 'member_left', 'member_added', 'member_removed',
                   'admin_granted', 'admin_revoked'
                 )),
  target_user_id TEXT REFERENCES users(id),
  old_value      TEXT,
  new_value      TEXT,
  created_at     TEXT NOT NULL
);
CREATE INDEX idx_channel_events_channel ON channel_events(channel_id);

-- Threads are derived: one row per top-level message that has at least one reply.
CREATE VIEW threads AS
SELECT root.id          AS root_message_id,
       root.channel_id  AS channel_id,
       root.user_id     AS started_by,
       root.created_at  AS started_at,
       COUNT(reply.id)  AS reply_count,
       MAX(reply.created_at) AS last_reply_at
FROM messages root
JOIN messages reply ON reply.thread_root_id = root.id
GROUP BY root.id, root.channel_id, root.user_id, root.created_at;
