-- Deterministic seed: 4 users, 20 notes, 6 log rows (30 rows). All timestamps precede the gym's
-- initial_time (2026-03-01T12:00:00Z).

INSERT INTO users (id, name, email, role) VALUES
  ('user_1', 'Ada Editor',   'ada@notes.example',   'editor'),
  ('user_2', 'Bob Viewer',   'bob@notes.example',   'viewer'),
  ('user_3', 'Cleo Editor',  'cleo@notes.example',  'editor'),
  ('user_4', 'Dev Viewer',   'dev@notes.example',   'viewer');

INSERT INTO notes (id, title, body, status, pinned, owner_id, created_at, updated_at) VALUES
  ('N-001', 'Welcome to Notes',           'Start here: how this workspace is organised.',        'active',   1, 'user_1', '2026-02-01T09:00:00Z', '2026-02-01T09:00:00Z'),
  ('N-002', 'Release checklist',          'Current checklist for the 4.2 release.',              'active',   0, 'user_1', '2026-02-02T09:00:00Z', '2026-02-20T10:00:00Z'),
  ('N-003', 'Release checklist (old)',    'Outdated checklist for the 3.x line. Do not use.',    'archived', 0, 'user_1', '2026-01-05T09:00:00Z', '2026-02-02T09:30:00Z'),
  ('N-004', 'Grocery list',               'Milk, eggs, coffee.',                                 'draft',    0, 'user_2', '2026-02-03T08:15:00Z', '2026-02-03T08:15:00Z'),
  ('N-005', 'Onboarding plan',            'Week one: accounts and tooling. Week two: shadowing.', 'active',   0, 'user_3', '2026-02-04T11:00:00Z', '2026-02-10T11:00:00Z'),
  ('N-006', 'Incident runbook',           'Who to page and in which order.',                     'active',   1, 'user_1', '2026-02-05T13:00:00Z', '2026-02-05T13:00:00Z'),
  ('N-007', 'Blog post ideas',            'Determinism, snapshots, state diffs.',                'draft',    0, 'user_3', '2026-02-06T14:30:00Z', '2026-02-06T14:30:00Z'),
  ('N-008', 'Team offsite agenda',        'Day one: planning. Day two: hike.',                   'active',   0, 'user_1', '2026-02-07T09:45:00Z', '2026-02-15T09:45:00Z'),
  ('N-009', 'Team offsite agenda 2025',   'Last year''s agenda, kept for reference.',            'archived', 0, 'user_1', '2025-02-07T09:45:00Z', '2025-03-01T09:00:00Z'),
  ('N-010', 'Quarterly goals',            'Draft goals for the next quarter.',                   'draft',    0, 'user_1', '2026-02-08T10:00:00Z', '2026-02-08T10:00:00Z'),
  ('N-011', 'API style guide',            'Naming, pagination and error conventions.',           'active',   0, 'user_3', '2026-02-09T10:00:00Z', '2026-02-18T16:00:00Z'),
  ('N-012', 'Support rota',               'Weekly rota for the support inbox.',                  'active',   0, 'user_3', '2026-02-10T10:00:00Z', '2026-02-24T10:00:00Z'),
  ('N-013', 'Reading list',               'Papers on reinforcement learning environments.',     'draft',    0, 'user_4', '2026-02-11T10:00:00Z', '2026-02-11T10:00:00Z'),
  ('N-014', 'Vendor contacts',            'Hosting, payroll and office suppliers.',              'active',   0, 'user_1', '2026-02-12T10:00:00Z', '2026-02-12T10:00:00Z'),
  ('N-015', 'Migration notes 2024',       'Steps taken during the 2024 database migration.',     'archived', 0, 'user_3', '2024-06-01T10:00:00Z', '2024-07-01T10:00:00Z'),
  ('N-016', 'Interview questions',        'Draft question bank for backend candidates.',         'draft',    0, 'user_3', '2026-02-13T10:00:00Z', '2026-02-13T10:00:00Z'),
  ('N-017', 'Office wifi',                'Guest network details are on the whiteboard.',        'active',   0, 'user_1', '2026-02-14T10:00:00Z', '2026-02-14T10:00:00Z'),
  ('N-018', 'Holiday schedule 2025',      'Office closures for 2025.',                           'archived', 0, 'user_1', '2025-01-02T10:00:00Z', '2026-01-02T10:00:00Z'),
  ('N-019', 'Retro action items',         'Draft: follow-ups from the last retrospective.',      'draft',    0, 'user_1', '2026-02-16T10:00:00Z', '2026-02-16T10:00:00Z'),
  ('N-020', 'Holiday schedule 2026',      'Office closures for 2026.',                           'active',   0, 'user_1', '2026-02-17T10:00:00Z', '2026-02-17T10:00:00Z');

INSERT INTO note_log (note_id, actor_id, action, at) VALUES
  ('N-001', 'user_1', 'created',        '2026-02-01T09:00:00Z'),
  ('N-002', 'user_1', 'created',        '2026-02-02T09:00:00Z'),
  ('N-002', 'user_1', 'edited',         '2026-02-20T10:00:00Z'),
  ('N-003', 'user_1', 'status_changed', '2026-02-02T09:30:00Z'),
  ('N-005', 'user_3', 'created',        '2026-02-04T11:00:00Z'),
  ('N-008', 'user_1', 'edited',         '2026-02-15T09:45:00Z');
