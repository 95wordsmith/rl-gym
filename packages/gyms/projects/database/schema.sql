-- Project Management gym schema.
-- Timestamps are ISO-8601 UTC strings (e.g. 2026-02-10T09:00:00Z); calendar dates are YYYY-MM-DD strings.

CREATE TABLE teams (
  id          TEXT PRIMARY KEY,
  name        TEXT NOT NULL UNIQUE,
  description TEXT
);

CREATE TABLE users (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  title      TEXT NOT NULL,
  team_id    TEXT NOT NULL REFERENCES teams(id),
  -- Organisation-wide role: decides which tools a user may call at all (gym.json -> environment.roles).
  role       TEXT NOT NULL CHECK (role IN ('stakeholder', 'contributor', 'project_lead', 'admin')),
  is_active  INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at TEXT NOT NULL
);
CREATE INDEX idx_users_name ON users(name);
CREATE INDEX idx_users_team ON users(team_id);

CREATE TABLE projects (
  -- Short uppercase key such as WEB or ATLAS; it prefixes every issue key of the project.
  key         TEXT PRIMARY KEY CHECK (length(key) BETWEEN 2 AND 10 AND key GLOB '[A-Z]*' AND key NOT GLOB '*[^A-Z0-9]*'),
  name        TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  visibility  TEXT NOT NULL DEFAULT 'public' CHECK (visibility IN ('public', 'private')),
  status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
  team_id     TEXT REFERENCES teams(id),
  created_by  TEXT NOT NULL REFERENCES users(id),
  created_at  TEXT NOT NULL
);

-- Project-level role of a user: viewer (read + comment), member (issue work), lead (members and sprints).
CREATE TABLE project_memberships (
  project_key TEXT NOT NULL REFERENCES projects(key),
  user_id     TEXT NOT NULL REFERENCES users(id),
  role        TEXT NOT NULL CHECK (role IN ('viewer', 'member', 'lead')),
  added_by    TEXT NOT NULL REFERENCES users(id),
  added_at    TEXT NOT NULL,
  PRIMARY KEY (project_key, user_id)
);
CREATE INDEX idx_memberships_user ON project_memberships(user_id);

CREATE TABLE sprints (
  id           TEXT PRIMARY KEY,
  project_key  TEXT NOT NULL REFERENCES projects(key),
  name         TEXT NOT NULL,
  goal         TEXT,
  state        TEXT NOT NULL CHECK (state IN ('planned', 'active', 'closed')),
  start_date   TEXT NOT NULL,
  end_date     TEXT NOT NULL,
  started_at   TEXT,
  completed_at TEXT,
  created_at   TEXT NOT NULL,
  CHECK (end_date >= start_date)
);
CREATE INDEX idx_sprints_project ON sprints(project_key);
-- At most one active sprint per project.
CREATE UNIQUE INDEX idx_sprints_one_active ON sprints(project_key) WHERE state = 'active';

CREATE TABLE labels (
  name        TEXT PRIMARY KEY,
  description TEXT
);

-- Tasks, bugs, stories and subtasks share this table (issue_type). A subtask is an issue with a parent.
CREATE TABLE issues (
  key            TEXT PRIMARY KEY,
  project_key    TEXT NOT NULL REFERENCES projects(key),
  number         INTEGER NOT NULL CHECK (number >= 1),
  issue_type     TEXT NOT NULL CHECK (issue_type IN ('story', 'task', 'bug', 'subtask')),
  title          TEXT NOT NULL,
  description    TEXT NOT NULL DEFAULT '',
  status         TEXT NOT NULL CHECK (status IN ('todo', 'in_progress', 'in_review', 'blocked', 'done')),
  priority       TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'critical')),
  reporter_id    TEXT NOT NULL REFERENCES users(id),
  assignee_id    TEXT REFERENCES users(id),
  parent_key     TEXT REFERENCES issues(key),
  sprint_id      TEXT REFERENCES sprints(id),
  due_date       TEXT,
  blocked_reason TEXT,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  completed_at   TEXT,
  UNIQUE (project_key, number),
  CHECK (key = project_key || '-' || number),
  CHECK ((issue_type = 'subtask') = (parent_key IS NOT NULL)),
  -- Subtasks are never planned into a sprint themselves; they follow their parent.
  CHECK (parent_key IS NULL OR sprint_id IS NULL),
  -- A deadline can never be earlier than the day the issue was created.
  CHECK (due_date IS NULL OR due_date >= substr(created_at, 1, 10)),
  CHECK ((status = 'done') = (completed_at IS NOT NULL)),
  CHECK ((status = 'blocked') = (blocked_reason IS NOT NULL))
);
CREATE INDEX idx_issues_project ON issues(project_key);
CREATE INDEX idx_issues_status ON issues(status);
CREATE INDEX idx_issues_assignee ON issues(assignee_id);
CREATE INDEX idx_issues_parent ON issues(parent_key);
CREATE INDEX idx_issues_sprint ON issues(sprint_id);

CREATE TABLE issue_labels (
  issue_key TEXT NOT NULL REFERENCES issues(key),
  label     TEXT NOT NULL REFERENCES labels(name),
  PRIMARY KEY (issue_key, label)
);

CREATE TABLE comments (
  id         TEXT PRIMARY KEY,
  issue_key  TEXT NOT NULL REFERENCES issues(key),
  author_id  TEXT NOT NULL REFERENCES users(id),
  body       TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_comments_issue ON comments(issue_key);

-- Attachment metadata only; file contents are not stored.
CREATE TABLE attachments (
  id           TEXT PRIMARY KEY,
  issue_key    TEXT NOT NULL REFERENCES issues(key),
  filename     TEXT NOT NULL,
  content_type TEXT NOT NULL,
  size_bytes   INTEGER NOT NULL CHECK (size_bytes >= 0),
  uploaded_by  TEXT NOT NULL REFERENCES users(id),
  created_at   TEXT NOT NULL
);
CREATE INDEX idx_attachments_issue ON attachments(issue_key);

-- Audit trail: every mutation made through a tool appends at least one row.
-- issue_key is NULL for project-level events (members, sprints, project creation).
CREATE TABLE activity_log (
  id          INTEGER PRIMARY KEY,
  project_key TEXT NOT NULL REFERENCES projects(key),
  issue_key   TEXT REFERENCES issues(key),
  actor_id    TEXT NOT NULL REFERENCES users(id),
  action      TEXT NOT NULL,
  field       TEXT,
  old_value   TEXT,
  new_value   TEXT,
  created_at  TEXT NOT NULL
);
CREATE INDEX idx_activity_issue ON activity_log(issue_key);
CREATE INDEX idx_activity_project ON activity_log(project_key);
