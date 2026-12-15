# 15. Troubleshooting

[← The command line](14-command-line.md) · [Handbook](README.md) · Next: [Glossary →](glossary.md)

Find the heading that matches where the problem shows, then the line that matches what you see.

## First, look at the two lights

At the bottom of the menu are two status lights. Hover over one to read its detail.

| Light | When it is not green | What to do |
|---|---|---|
| **Workers** | "No worker is running: queued runs will not start." | Start the platform's worker ([Starting and stopping](#starting-and-stopping)). Runs, rollouts and validations wait in the queue until one is running. |
| **Sandbox** | The sandbox is unavailable. | Uploaded gyms and Python verifiers cannot be used until it is back. Built-in and imported gyms are not affected. Check that Docker is running. |

Most "nothing is happening" problems are one of these two.

## Starting and stopping

**The page does not open (http://localhost:3000).** The platform is not running, or is still starting — the
first start takes a few minutes. Check with `docker compose ps`; every service should be *running* or
*healthy*. Start it with `docker compose up -d`.

**It ran before; after an update something is wrong.** Rebuild, so that every part runs the same version:

```
docker compose up --build -d
```

**"Port is already in use".** Another program is using the same port. Stop that program, or choose
another port in the settings file `.env` — for the application `RLGYM_WEB_PORT=3001`, for the programming
interface `RLGYM_API_PORT` — and start the platform again.

**I cannot sign in.** The e-mail address and password are the ones set in `.env` at installation — if you
changed the password in the application since, the new one applies. If you are locked out, create an
administrator from the command line ([chapter 14](14-command-line.md#accounts)). After too many attempts
in a short time the platform asks you to wait a minute.

**On a brand-new installation, the administrator from `.env` cannot sign in at all.** The password there
must have at least 12 characters. If it is shorter the account is not created, and the platform's log says
so (`docker compose logs api`). Choose a longer password in `.env` and start the platform again.

**To see what a part of the platform is saying:** `docker compose logs api`, `docker compose logs worker`.
Secrets are never written to these logs.

## Models

**"Test connection" fails.**

| Message is about | Likely cause | Fix |
|---|---|---|
| Not reachable, connection refused | The address is wrong, or the service is not running. | For Ollama: is Ollama running? From a Docker installation the address is `http://host.docker.internal:11434`, not `localhost`. |
| Unauthorized, invalid key | The key is wrong, expired, or belongs to another provider. | Edit the model and paste the key again. |
| Model not found | The model name is misspelled, or not downloaded. | Use the exact name the provider lists. For Ollama: `ollama pull <name>` first. |
| The address is not allowed | The address points at an internal service the platform refuses to contact. | Use the provider's public address. |

**The model answers in text but never calls a tool.** Not every model can call tools. Set **Tool calling**
to **ReAct** ([chapter 6](06-models.md#tool-calling-auto-native-or-react)), which asks for tool calls in
plain text and works with any model. If it still does not use tools, the model is too small for agentic
work.

**A local model is extremely slow.** This is the most common disappointment with local models, and it has
a simple cause: before the model can write one word, it must read everything it is sent — the
instructions and the description of *every tool it may use*. A large gym has 60 to 260 tools; their
descriptions alone can be ten thousand words. On an ordinary computer a mid-sized model may need minutes
for that, on every step.

What helps, in order of effect:

1. **Give the task fewer tools.** In the task form, section G, choose **Allowed tools** and tick only the
   tools the job needs ([chapter 7](07-tasks.md#section-g--execution)). Ten tools instead of ninety turns
   minutes into seconds.
2. **Use a smaller model**, or one that fits entirely in your graphics card's memory.
3. **Set a smaller context window** in the model's settings (for example 8192) — if the task's tools fit
   in it. A window larger than the graphics card can hold pushes the model onto the much slower main
   processor.
4. **Switch off "thinking"** for models that have it: in the model's extra parameters put
   `{"think": false}`.
5. **Raise the task's time limit** (section G, **Max time**) if the model is slow but capable.

A hosted model has none of these problems; it costs money instead.

**The computer runs out of memory, or everything freezes, when a local model starts.** The model was loaded
with a far larger context window than it needs. Edit the model, set **Context window** to `8192`, save, and
unload the running copy with `ollama stop <model>` in a terminal (`ollama ps` shows what is loaded and how
much memory it takes). Why this happens is explained in [chapter 6](06-models.md#using-ollama).

**A run stopped with the reason *token_limit*.** It used up the task's allowance of tokens (section G,
**Max tokens**). It was still evaluated. Restrict the tools — their descriptions are sent again on every
step — or raise the allowance.

**A run ended as *error* with a message about context length.** The conversation grew larger than the
model can read at once. Restrict the tools, use a model with a larger context window, or — for Ollama —
raise the context window in the model's settings.

**Costs show as "—".** No prices were entered for the model. Edit it and fill in the price per million
tokens ([chapter 6](06-models.md#tokens-and-cost)).

## Runs

**A run stays "queued".** No worker is running — see the **Workers** light. With a rollout, runs also wait
their turn: only as many proceed at once as the rollout's concurrency allows.

**A run ended as *timed out*.** It reached the task's time limit. It was still evaluated on what it had
done so far. Either the model is too slow ([above](#models)) or the limit is too tight — raise **Max time**
in section G of the task.

**A run ended as *error*.** Open it: the reason is at the top, and the last entries of the trajectory show
where it happened. Typical causes: the model's service became unreachable or overloaded, the key was
rejected, or the service refused the request. Temporary failures are retried a few times first — the
trajectory shows each retry — so an error means the retries were used up or the failure was not a
temporary one.

**A run ended as *error*: "The worker executing this run stopped responding".** The worker was stopped or
restarted while the run was in progress, and the platform closed the run. Start it again with **Re-run**.

**A run *failed* although the agent did the job.** Open the **Evaluation** tab. Each verifier shows what
it expected and what it found.

- A verifier of yours expected something slightly different from what a correct solution produces — for
  instance exact wording where any wording would do. Fix the verifier.
- The **collateral-damage check** failed: the agent did the job *and* changed something else. The check
  lists the unexpected changes. That is a genuine failure
  ([chapter 8](08-verifiers.md#the-collateral-damage-check)).
- The agent did it in a way the task did not foresee. Decide whether that way is acceptable, and adjust
  the verifiers.

**A run *succeeded* but did the wrong thing.** The verifiers are too weak. Add one that fails on what you
saw, then validate the task again — validation confirms the verifiers still fail on the untouched
database.

**The agent stopped after one step, saying it was done.** With **Stop on completion** on, the first reply
without a tool call counts as the final answer. Small models often "announce" what they will do instead of
doing it. Use a stronger model, or switch **Stop on completion** off so the agent must explicitly submit
its answer ([chapter 7](07-tasks.md#section-g--execution)).

**The Environment state tab says the working database was removed.** The retention period passed. The
final state, the trajectory and the evaluation are all still there
([chapter 12](12-admin-and-settings.md#storage-and-clean-up)).

## Tasks

**A task is *invalid*.** Open its **Validation** panel; the failed check says why.

| Failed check | Meaning | Fix |
|---|---|---|
| Oracle solution reaches terminal reward 1.0 | Following the reference solution does not satisfy the verifiers. | Either the solution or a verifier is wrong. Replay the solution in the Tool Explorer and compare with what the verifiers expect. |
| Verifiers fail on the untouched initial state | The task is already "done" before the agent starts. | The verifiers check something that is true from the beginning. Make them check for the *change*. |
| Two oracle runs produce identical final states | The result is not repeatable. | Something depends on chance or on the real time. Report it as a gym bug if the gym is not yours. |
| Environment can be initialised | The starting database could not be built or found. | The seed database or snapshot the task starts from is missing. Choose another in section F. |

**Many tasks show *Validating…* — after the first start, after an update, or after a gym's default database
was changed.** This is normal for a while. The worker checks the tasks one after another, and a task keeps the
label until its turn has come and its check has finished. Tasks that are already *validated* can be used
meanwhile. If the number of validated tasks has not grown for ten minutes, look whether the worker is
running (`docker compose ps`), then start the platform's two programs again:

```
docker compose restart api worker
```

Every time it starts, the platform puts each task that is still waiting back in the queue.

**A task that was *validated* is now *draft* and says it must be validated again.** Something it depends on
changed: the task itself, the gym's version, or the database it starts from — for instance the gym's
default database was changed ([chapter 4](04-databases.md#choosing-the-default-database)). Press
**Validate**.

**A task became *invalid* after the gym's default database was changed.** The task was written for
particular records, and the new default does not contain them. Either pin the task to the seed database it
was written for (section F, **Seed database**), or rewrite it for the new data.

**"Benchmarks only run validated tasks."** A benchmark can be run only when every task in it is validated.
Validate or fix the tasks listed.

## Databases and seeds

**A seed file is rejected.** The check lists the reasons. The common ones:

| Reason | Fix |
|---|---|
| A required column has no value | Supply the value in the file. |
| A row points at a record that does not exist | Add the missing record, or remove the row. Rows must be consistent with each other. |
| Two rows have the same identifier | Remove the duplicate. |
| The file shares no table with the gym | It is data for a different gym. (Extra tables or columns are not a problem: they are ignored, and you are told which.) |
| A statement that does something other than add rows | A seed file may only add rows ([chapter 13](13-security.md)). Remove table definitions, `DROP`, `DELETE`, `UPDATE` and the like. |
| No user to act as | The data has no user matching the gym's rule. Name one with **Acting user**. |
| Too large, or too slow to load | The limits are 200 MB and three minutes. Split the data or trim it. |

**A seed database cannot be deleted.** Either it shipped with the gym (those are permanent), or tasks
start from it — the message names them. Point those tasks elsewhere first.

**Tool tests fail on my new seed database but pass on the default.** Read the failures. Often the tools
are fine and the *test* assumed particular records. Such a case should look up its own subject
([chapter 11](11-building-a-gym.md#tool-test-cases)). If a tool really misbehaves on your data, the data
may break a rule the gym relies on.

**"Reset" did not change my open session.** By design. Resetting a seed database rebuilds the *original*;
sessions and runs keep their own copies. Reset the session itself in the Tool Explorer
([chapter 5](05-tools.md#trying-a-tool-by-hand)).

**The SQL console rejects my query.** It accepts a single read-only statement (`SELECT` or `WITH`). It is
for looking, not changing. To change data, use tools in the Tool Explorer.

## Gyms

**A gym appears under "Gyms that could not be loaded".** Its files are damaged or inconsistent; the reason
is shown in **Settings → Platform & retention**. Check it with `gymctl validate`
([chapter 14](14-command-line.md#gym-developer-commands)).

**Uploading a package fails.** Step 2 of the wizard lists the problems: usually a missing required file, a
manifest that does not match the format, or a size limit. `gymctl validate` finds the same problems before
you upload.

**Validation of an uploaded gym fails.** Step 5 lists every check. Fix the package and upload it again
with the same id and version.

**Tool calls in an uploaded gym take seconds.** Expected: each call starts a fresh sandbox
([chapter 11](11-building-a-gym.md#what-sandboxed-means-for-an-uploaded-gym)).

**A tool result says `INTERNAL_ERROR`.** The tool itself broke — a bug in the gym, not a mistake by the
agent. The platform records it as a gym bug
([chapter 5](05-tools.md#when-the-platform-reports-a-gym-bug)). Run the gym's tool tests to find it.

## Results and numbers

**The dashboard is empty.** There are no finished runs yet. The platform never shows sample figures.

**My test runs do not appear in the statistics.** Runs of the testing-only *scripted* model are left out
on purpose. Tick **Include scripted test runs** to see them.

**Two runs of the same task with the same model gave different results.** The *environment* is repeatable;
the *model* usually is not — most models vary from one attempt to the next. That is exactly what
rollouts with several attempts measure ([chapter 10](10-batches-and-analytics.md#consistency-passk-and-passk)).

**A success rate looks too good.** Check three things: are the verifiers strict enough, is the
collateral-damage check on, and was every task validated?

## Space and speed

**The disk is filling up.** Run the clean-up, or lower the retention period
([chapter 12](12-admin-and-settings.md#storage-and-clean-up)).

**Everything is slow during a large rollout.** Lower the rollout's concurrency. Each concurrent run uses
processor time, memory and — for a local model — the same graphics card.

## Still stuck?

1. Read the message again; the platform tries to say what to do next.
2. Look at the logs: `docker compose logs api` and `docker compose logs worker`.
3. Reproduce the problem with the smallest case you can — one task, one run.
4. When reporting it, include: what you did, what you expected, what happened, and the relevant lines of
   the log. **Never include a key or a password.**

Next: [words used in this handbook →](glossary.md)
