# Security

What the platform protects, how, and what is knowingly left as residual risk. Tests that pin each control
are named in brackets.

## 1. Threat model

| Actor | Can do | Must not be able to do |
|---|---|---|
| Anonymous network client | Reach `/api/health`, the sign-in endpoint and the UI's static files | Read or change anything else |
| Viewer | Read gyms, tasks, runs, results | Start runs, run SQL, upload, change anything |
| Researcher | Create tasks, run models, use the SQL console, upload databases and gym packages | Manage users or settings, activate gyms, read stored credentials, reach other hosts through the platform |
| Admin | Everything above plus users, settings, audit log, gym activation | Read stored provider keys back (nobody can) |
| **Uploaded gym code / Python verifiers** (untrusted) | Compute on the data handed to it inside one container | Reach the network, the host file system, the platform's database, secrets or other runs |
| A model under evaluation | Call the tools a task exposes, with the acting principal's permissions | Call anything else, exceed its limits, influence its own evaluation except through the environment state |

## 2. Authentication

- Passwords are hashed with **argon2id**; a password policy applies (minimum length, no trivially weak
  values). Sign-in failures are indistinguishable for unknown users and wrong passwords.
- Sessions are signed JWTs in an **HttpOnly, SameSite=Lax** cookie (`Secure` when `RLGYM_COOKIE_SECURE=true`,
  which is required behind HTTPS). The token is never exposed to JavaScript and never returned in a body.
- API keys (`rlg_<prefix>_<secret>`) are stored as hashes, shown once at creation, revocable, optionally
  expiring, and carry the role of their owner.
- The first administrator comes from `RLGYM_ADMIN_EMAIL` / `RLGYM_ADMIN_PASSWORD` (only while no user exists)
  or from `python -m rlgym_platform.cli create-admin`.
- Deactivation and role changes apply on the user's next request (the user row is loaded per request).
- Sign-in is rate-limited per IP and per e-mail address; expensive endpoints are rate-limited per user.

[`tests/integration/test_auth_api.py`, `tests/security/test_rbac.py`]

**Limitation:** sessions are stateless. Signing out deletes the cookie, but a token that was copied before
remains valid until it expires (`RLGYM_SESSION_TTL_MINUTES`, default 12 h) unless the user is deactivated.

## 3. Authorization (RBAC)

Roles: `viewer` < `researcher` < `admin`, enforced by the API on every operation. The UI hides what a role
cannot do, but that is convenience, not protection.

| Minimum role | Operations |
|---|---|
| public | health, sign-in, sign-out |
| viewer | every read (gyms, tools, databases, tasks, runs, batches, analytics, settings values) and their own account / API keys |
| researcher | tasks, templates, the task workbench, runs and run control, batches, chat sessions (change/delete: **owner or admin only**), task reviews (stop/delete: **the person who asked for it or admin only**), a gym's default system message, environment instances, read-only SQL console, database upload/import/delete, snapshots, gym upload and validation, models (change/delete: **creator or admin only**) |
| admin | users, runtime settings, audit log, gym activate / archive / delete, template reset, retention clean-up, **connecting an external PostgreSQL database** |

`tests/security/test_rbac.py` holds this matrix operation by operation and fails when the API exposes an
operation that is not listed, so a new endpoint cannot ship with an undecided permission.

## 4. Cross-site requests

- CORS allows only the origins in `RLGYM_CORS_ORIGINS`, with credentials.
- On unsafe methods authenticated by cookie, an `Origin` header that is neither in that list nor the API's
  own host is refused. Browsers send `Origin` on every cross-site unsafe request, so together with
  `SameSite=Lax` this is the CSRF defence. A request without an `Origin` header (a script or CLI that sends
  the cookie deliberately) is accepted. Bearer tokens and API keys are not ambient credentials and are exempt.
- Responses carry `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a restrictive
  `Referrer-Policy` and `Cache-Control: no-store` by default.

## 5. Secrets

- Provider API keys and external database DSNs are encrypted at rest with Fernet (`RLGYM_ENCRYPTION_KEY`).
  The API only ever returns a mask (`••••••••abcd`); there is no endpoint that returns a stored secret.
- Changing a model's provider or endpoint requires entering its key again, so a stored key can never be
  redirected to another host.
- Log records pass through a redaction filter (keys, tokens, passwords, DSNs); request bodies are not logged.
- `.env.example` contains no secrets. `.env` is git-ignored and excluded from Docker build contexts. In
  `prod` the API refuses to start without `RLGYM_SECRET_KEY`, `RLGYM_ENCRYPTION_KEY` and
  `RLGYM_DATABASE_URL` (in `dev` it generates development secrets in the data directory and says so).

[`tests/integration/test_catalog_api.py::test_credentials_are_encrypted_masked_and_never_returned`]

## 6. SQL

- Platform queries use SQLAlchemy with bound parameters throughout; table and column names that come from
  requests are checked against the reflected schema and quoted.
- The **SQL console** (gym templates, uploaded databases, snapshots, run states) is read-only by three
  independent means: the statement is parsed and must be a single `SELECT` / `WITH` (no `ATTACH`, `PRAGMA`,
  extension loading, multiple statements); the connection is opened read-only (`mode=ro` + `query_only`
  for SQLite, a read-only transaction for PostgreSQL); and results are capped by a row limit and a timeout.
- Verifier SQL goes through the same guard and is rejected when a task is saved if it is not a read-only
  statement.
- SQL dump import executes into a fresh, private SQLite file with an authorizer that rejects `ATTACH`,
  `PRAGMA` writes and extension loading.

[`tests/integration/test_runs_api.py`, `test_catalog_api.py`, `tests/unit/envruntime/…sqlguard…`]

## 7. Uploads

- Gym packages: size limit before reading, ZIP entry-count and unpacked-size limits (ZIP bombs), rejection
  of absolute paths, `..`, drive letters, symlinks and special files, extraction into a fresh directory,
  static manifest checks — all before any code from the package is touched.
- Database files: size limit, SQLite header and integrity check, foreign-key check.
- An upload can never replace a built-in gym, and an activated version is immutable.

[`tests/sandbox/test_upload_flow.py::test_malicious_archives_are_rejected_before_anything_runs`]

### Seed databases uploaded for a gym

A seed is data, and it is treated as untrusted data.

- A **`.sql` script** is executed statement by statement under a SQLite authorizer that allows inserting
  into the gym's own tables and reading them, and nothing else: no `CREATE` / `ALTER` / `DROP`, no `DELETE`
  or `UPDATE`, no `ATTACH`, no pragmas, no `load_extension` or other unsafe functions. The first refused
  statement aborts the load and nothing is stored.
- A **SQLite file** is never used as a database of the platform. It is opened read-only with
  `trusted_schema = OFF`, it is not attached to another connection, and its rows are copied table by table
  into a database built from the gym's own schema. Views, triggers and virtual tables of the uploaded file
  therefore never run.
- Limits: the upload size limit (`max_database_upload_mb`), 50 MB for SQL text, and 180 s for the load.
- The result must be consistent: all foreign keys hold, and a user to act as exists.
- Uploading and checking need the researcher role; choosing the default, resetting and deleting need admin.
- Look-up queries inside tool test cases (`{"$sql": …}`) pass the same read-only SQL guard as the console.

[`tests/unit/envruntime/test_envruntime_seedsql.py`, `tests/integration/test_seeds_api.py`,
`tests/sandbox/test_upload_flow.py` (a hostile seed is refused for a sandboxed gym as well)]

**Residual risk:** a seed script can make the server do work for up to the load time limit and can occupy
temporary disk space up to the size its statements produce within that time; both are bounded by the limits
above and by the per-user rate limit on uploads, not eliminated.

## 8. Sandbox for untrusted code

Code from uploaded gym packages (tools, seed, init hooks) and every Python verifier runs **only** in
one-shot containers started by the sandbox runner. Built-in gyms are part of the platform's own code base and
run in-process.

Each container is started with:

| Flag | Effect |
|---|---|
| `--network none` | no network at all (loopback only) |
| `--read-only` | read-only root file system |
| `--tmpfs /work`, `--tmpfs /tmp` (size-limited, `noexec`) | the only writable paths; gone with the container |
| `--user 65534:65534` | non-root |
| `--cap-drop ALL`, `--security-opt no-new-privileges` | no capabilities, no privilege escalation |
| `--memory`, `--memory-swap`, `--cpus`, `--pids-limit` | resource limits |
| wall-clock timeout, then `docker kill` | runaway code is stopped |
| no volumes, no host environment | package and database travel over stdin/stdout as JSON-RPC |

The host keeps policy, permission checks, argument validation, limits, the step log, snapshots, diffs and all
non-Python verifiers; the container only executes the package's function and returns data, which is
validated again on the host.

[`tests/sandbox/test_containment.py` runs hostile code in real containers and asserts: no network, uid 65534,
no capabilities, read-only file system, no host files or environment, timeout, memory and PID limits.]

### Residual risks (accepted, documented)

1. **Docker socket.** The sandbox runner needs the Docker socket to start containers, and access to that
   socket is root-equivalent on the host. Mitigations: only the small runner service mounts it — the API and
   the workers never do; the runner accepts a fixed set of operations, requires a bearer token, is not
   published to the host, and builds the `docker run` command line itself (callers cannot pass flags,
   images or mounts). A compromise of the runner process is a compromise of the host. For stronger
   isolation run the runner on a dedicated host or VM, or replace Docker with gVisor / Kata / Firecracker.
2. **Container escape.** Containers share the host kernel. A kernel or runtime vulnerability could be used
   by malicious package code. Keep Docker patched; treat gym upload as a privileged action (researcher) and
   activation as an administrative decision.
3. **Validation runs the package's own code.** An uploaded gym's tools and tests execute during its
   validation (inside the sandbox). A passing report means "the package behaves as its own tests and oracle
   tasks say", not "the package is honest": a malicious author could ship tools that behave differently from
   their description. Review packages before activating them; activation is admin-only for this reason.
4. **Denial of service by cost.** Sandbox operations are limited in CPU, memory, time and concurrency, but a
   researcher can still queue expensive work. Rate limits and the concurrency settings bound it.
5. **Per-call overhead.** Every tool call of an uploaded gym starts a container (roughly 2–4 s on a
   developer machine). That is the price of statelessness; built-in gyms are unaffected.

## 9. Environment isolation

Every run, every chat session, every Tool Explorer instance and every working copy of the task form gets a private
copy of the gym's template database; no agent action ever writes to the template. Tools run inside a transaction that is rolled back on any error, read-only tools
run with writes disabled at the connection level, and a tool's permissions are checked against the acting
principal's role before it executes. Verifiers read the final state from a snapshot, never from the agent's
claims.

### Models that read untrusted text

Tool results, task texts and gym documents can contain instructions written by somebody else. A model in a run or a
chat can only call the tools of its gym on its private database copy, so following such an instruction spoils that
copy and nothing more. A model that reviews a task has no tools of the gym: it receives the task, the results of the
automatic checks and, if wanted, a run as material marked as data, and can only hand in an opinion, which changes
nothing. What models write is shown as text: the Markdown reader of the web application never produces HTML, and links are only
made for `http(s)` addresses and places inside the application.

Two things follow for people. A chat or a review sends the task, the conversation and the tool results to the
provider of the chosen model, as a run does; use a local model for data that must not leave the machine. And every
user of the platform can read every chat session.

## 10. Audit log

Sign-ins (and failures), user, model, task, gym, database, snapshot, batch and settings changes, uploads and
clean-ups are recorded with actor, target, time and IP in the same transaction as the action. Secrets are
never written to it. Administrators read it under Settings → Audit log.

## 11. Deployment checklist

- Generate secrets with `python -m rlgym_platform.cli gen-keys`; never reuse the development ones.
- Serve the UI and API over HTTPS and set `RLGYM_COOKIE_SECURE=true`; set `RLGYM_CORS_ORIGINS` to the UI's
  exact origin.
- Keep Postgres, Redis and the sandbox runner off public networks (the compose file binds published ports to
  127.0.0.1 and does not publish the runner at all). Redis has no password in the compose file; it is only
  reachable inside the compose network and on the host's loopback.
- Change the bootstrap administrator's password after the first sign-in.
- Back up the Postgres volume and the platform data volume; without `RLGYM_ENCRYPTION_KEY` the stored
  credentials cannot be decrypted.
