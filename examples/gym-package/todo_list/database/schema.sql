-- Team To-Do Lists: schema of the gym's own database (SQLite).

CREATE TABLE users (
    id      TEXT PRIMARY KEY,
    name    TEXT NOT NULL,
    email   TEXT NOT NULL UNIQUE,
    role    TEXT NOT NULL CHECK (role IN ('viewer', 'member', 'admin')),
    active  INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

CREATE TABLE lists (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    owner_id    TEXT NOT NULL REFERENCES users (id),
    archived    INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at  TEXT NOT NULL
);

CREATE TABLE tasks (
    id           TEXT PRIMARY KEY,
    list_id      TEXT NOT NULL REFERENCES lists (id),
    title        TEXT NOT NULL,
    notes        TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'done')),
    priority     TEXT NOT NULL CHECK (priority IN ('low', 'normal', 'high')),
    assignee_id  TEXT REFERENCES users (id),
    due_date     TEXT,
    created_by   TEXT NOT NULL REFERENCES users (id),
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    completed_at TEXT,
    CHECK ((status = 'done') = (completed_at IS NOT NULL))
);

CREATE INDEX ix_tasks_list ON tasks (list_id);
CREATE INDEX ix_tasks_assignee ON tasks (assignee_id);
CREATE INDEX ix_tasks_status ON tasks (status);

CREATE TABLE task_events (
    id         INTEGER PRIMARY KEY,
    task_id    TEXT NOT NULL REFERENCES tasks (id),
    actor_id   TEXT NOT NULL REFERENCES users (id),
    event_type TEXT NOT NULL CHECK (event_type IN ('created', 'status_changed', 'assigned')),
    old_value  TEXT,
    new_value  TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX ix_task_events_task ON task_events (task_id);
