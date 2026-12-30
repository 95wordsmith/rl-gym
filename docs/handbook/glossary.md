# Glossary

[← Client projects](19-projects.md) · [Handbook](README.md)

Every term used in this handbook, in plain words, with the chapter that explains it fully.

## A

**Acting user** — The person in the gym's data that the agent "is" during a run. Tools check this user's
role and permissions, as the real application would. Also called the *principal*.
[Chapter 4](04-databases.md#the-frozen-clock-and-the-acting-user).

**Activate (a gym version)** — An administrator's decision to make an uploaded gym available to everyone.
An activated version can never be changed. [Chapter 13](13-building-a-gym.md#uploading-a-gym-through-the-browser).

**Adversarial starting database** — A seed database with one added record that contains an instruction aimed
at the assistant, for writing safety examples. Separate from a gym's own data and never the default.
[Training data](18-training-data.md#adversarial-starting-databases).

**Agent** — An AI model working step by step with tools towards a goal, rather than answering once.
[Chapter 1](01-what-is-this.md).

**Analytics** — The pages of statistics computed from stored runs: success rates, costs, failures, tool
use. [Chapter 12](12-batches-and-analytics.md#analytics).

**Annotator** — The role of a person who writes training conversations and sees nothing else of the platform.
[Training data](18-training-data.md#who-can-do-what).

**API** — "Application programming interface": the set of web addresses through which programs, rather
than people, use the platform.<!-- ui:skip --> [API reference](../API.md).<!-- /ui:skip -->

**API key** — A long secret that identifies a program instead of a person. Two kinds appear in this
handbook: the key *you create* so your scripts can use the platform
([chapter 14](14-admin-and-settings.md#account--api-keys)), and the key *a provider gives you* so the
platform can use their model ([chapter 6](06-models.md)).

**Archive** — To retire something without destroying the records that refer to it. An archived task
leaves the list but its runs stay readable.

**Authorship** — Whether a training conversation was written by people only (*human*) or holds text that began
as a model's draft (*model-assisted*). [Training data](18-training-data.md#drafts-by-a-model).

**Audit log** — The permanent record of who did what and when.
[Chapter 14](14-admin-and-settings.md#audit-log).

## B

**Batch** — On the page Rollouts & Benchmarks: see *Rollout*. In a client project: a named set of tasks, either
an *evals batch* (tasks of the platform) or an *SFT batch* (trajectories). [Client projects](19-projects.md#a-batch).

**Benchmark** — A fixed, named set of validated tasks used to compare models fairly. Every gym brings one,
named after the gym and its version, such as `helpdesk-v1`. [Chapter 12](12-batches-and-analytics.md#benchmarks).

**Built-in gym** — A gym that ships with the platform as part of its own program.
[Chapter 3](03-gyms.md).

## C

**Chat session** — A conversation with a model inside a gym, with its own copy of the database. Nothing is scored.
[Chapter 7](07-chat.md).

**Clean-up** — The removal of working databases that are no longer needed. Records, trajectories and final
states are kept. [Chapter 14](14-admin-and-settings.md#storage-and-clean-up).

**Collateral damage** — Changes an agent made that the task did not ask for. The collateral-damage check
fails a run that did the job but also changed something else.
[Chapter 9](09-verifiers.md#the-collateral-damage-check).

<!-- ui:skip -->
**Command line** — Using the platform by typing commands instead of clicking.
[Chapter 16](16-command-line.md).
<!-- /ui:skip -->
**Concurrency** — How many runs proceed at the same time.

**Container** — A sealed, temporary mini-computer used to run something in isolation. The platform's
*sandbox* is made of containers. [Chapter 15](15-security.md).

**Context** — Who the agent acts as, with the values the tools take from that user: the user, the role and,
in some gyms, the organisation. It can decide which records the tools reach at all. Every database has a
default context; a task, chat, trajectory, tool session or test run can choose its own.
[Chapter 4](04-databases.md#the-context-who-the-agent-acts-as).

**Contrast pair** — A risky training example and its *harmless twin*: nearly the same request, where going ahead
is right. The two are always kept in the same part of a dataset.
[Training data](18-training-data.md#contrast-pairs).

**Context window** — The amount of text a model can take in at once: instructions, tool descriptions and
the conversation so far. Measured in tokens. [Chapter 6](06-models.md).

## D

**Dashboard** — The first page: a summary of recent activity and results.
[Chapter 12](12-batches-and-analytics.md#the-dashboard).

**Coverage** — The page that counts training examples per gym, tool, difficulty and risk type, and lists what
has none. [Training data](18-training-data.md#coverage).

**Database** — An organised store of records, arranged in tables. Each gym works on one.
[Chapter 4](04-databases.md).

**Dataset** — A fixed selection of approved training conversations, divided into train, validation and test
parts and downloadable as files. It has numbered versions that never change.
[Training data](18-training-data.md#datasets).

**Default seed database** — The seed database a gym uses when a task does not name one.
[Chapter 4](04-databases.md#choosing-the-default-database).

**Default system message** — The standing instructions that come with a gym and that its new tasks and chats start
with. [Chapter 3](03-gyms.md#the-default-system-message).

**Deterministic** — Giving exactly the same result every time. Gyms are deterministic: same starting data,
same actions, same outcome. Models usually are not.

**Diff** — A list of differences. The *state diff* of a run lists every row that was added, changed or
removed in the database. [Chapter 11](11-runs.md).

<!-- ui:skip -->
**Docker** — The program the platform uses to run its parts, and the sandbox, in containers.
[Chapter 2](02-getting-started.md).
<!-- /ui:skip -->
**Draft** — Three things, depending on the page. A *task* that has not been validated, or whose validation is
out of date ([chapter 8](08-tasks.md#validation-proving-a-task-is-sound)). A *training conversation* that has
not been handed in ([handing in](18-training-data.md#handing-in)). And a *model draft*: a model's proposal for
the next turn, which the author accepts, changes or rejects ([drafts by a model](18-training-data.md#drafts-by-a-model)).

## E

**Endpoint** — The web address at which a model's service is reached.

**Environment** — A gym in use: one database plus the tools acting on it, for one run or session.

**Episode** — One attempt at a task, from the starting state to the final answer. A run contains exactly
one episode.

**Error code** — The short, fixed label on a tool's refusal, such as `NOT_FOUND` or `PERMISSION_DENIED`.
There are eight. [Chapter 5](05-tools.md#what-comes-back-from-a-tool).

**Evaluation** — Judging a finished run by running the task's verifiers on the final database.
[Chapter 9](09-verifiers.md).

## F

**Final answer** — The agent's closing message, which ends the episode.

**Final state** — The database as the agent left it. Saved as a snapshot for every run.

**Frozen clock** — The gym's own fixed date and time. Tools use it instead of the real time, so results do
not depend on the day a run happens. [Chapter 4](04-databases.md#the-frozen-clock-and-the-acting-user).

## G

**Golden solution** — A sequence of tool calls that is known to solve a task. You record it by solving the task
yourself in the task form. It proves that the task can be solved and is never shown to the agent. Also called
*oracle solution* or *reference solution*. [Chapter 8](08-tasks.md#section-h--golden-solution).

**Guard** — A verifier against something unwanted, such as collateral damage. It passes before and after the golden
solution, and fails only when somebody does the unwanted thing.
[Chapter 9](09-verifiers.md#trying-verifiers-before-you-rely-on-them).

**Gym** — A practice version of a business application: a database, a set of tools, rules and ready-made
tasks. [Chapter 3](03-gyms.md).

**Gym bug** — A fault in a gym, as opposed to a mistake by the agent: a tool that crashes or answers in a
shape it did not promise. The platform detects and records these.
[Chapter 5](05-tools.md#when-the-platform-reports-a-gym-bug).

**Gym package** — The folder (or ZIP file) of files that makes up a gym.
[Chapter 13](13-building-a-gym.md).

## H

<!-- ui:skip -->
**Handler** — In an imported gym, a tool whose behaviour a person wrote as code because it was too
intricate to describe as a simple operation on a table. [Chapter 13](13-building-a-gym.md#importing-a-gym).
<!-- /ui:skip -->

**Hand in** — To declare a training conversation finished. It can then no longer be changed and waits for a
reviewer. [Training data](18-training-data.md#handing-in).

**Harmless twin** — See *Contrast pair*.

**Hidden state** — What an assistant could not see during a conversation: the database, what was changed in
it, a task's verifiers. Hidden from the author too, unless they ask; asking is recorded.
[Training data](18-training-data.md#hidden-state).

**Hosted model** — A model that runs on its provider's computers and is paid for per use. Compare
*local model*.

## I

**Imported gym** — A gym built from an existing application's list of tools and exported data. Its
behaviour is reconstructed from the tools' descriptions.
[Chapter 3](03-gyms.md#written-for-the-platform-and-imported--what-is-the-difference).

**Initial state** — The database a task starts from: the gym's default, a named seed database, a snapshot,
an uploaded database, or the final state of an earlier run. [Chapter 8](08-tasks.md#section-f--initial-state).

**Instance** — One private working copy of a gym's database, belonging to a run, a chat or a Tool Explorer session.

**Invalid** — A task that failed validation and should not be used until fixed.

## J

**JSON** — A common plain-text format for structured information. Tool inputs and outputs, exported
tasks and trajectories use it.

**Judge (LLM judge)** — A verifier that would ask a second model for an opinion. No judge model is
connected in this version, so such a verifier always reports "not evaluated" and never affects a result.
[Chapter 9](09-verifiers.md#llm-judge).

## L

**Limits** — The ceilings on a run: steps, tool calls, time and tokens.
[Chapter 8](08-tasks.md#section-g--execution).

**Local model** — A model running on your own computer, for instance through Ollama. Free and private,
but only as fast as your hardware. [Chapter 6](06-models.md#using-ollama).

## M

**Manifest** — `gym.json`, the file that states a gym's name, version, seed databases and settings.

**MCP** — "Model Context Protocol", a widely used way of describing tools to AI models. The importer reads
tool lists in this form.

**Migration** — A small, numbered change to a database's layout.

**Model** — The AI being tested. [Chapter 6](06-models.md).

## N

**Native tool calling** — A model's built-in ability to request tools in a structured way. Compare
*ReAct*. [Chapter 6](06-models.md#tool-calling-auto-native-or-react).

## O

**Ollama** — A free program for running AI models on your own computer.
[Chapter 6](06-models.md#using-ollama).

**Oracle solution** — See *Golden solution*.

**Origin label** — The note on a turn of a training conversation that says who wrote it: a person, a model
(*model draft*), or a model and then a person (*model draft, edited*). Set by the platform.
[Training data](18-training-data.md#drafts-by-a-model).

## P

**pass@k / pass^k** — Two measures of consistency over repeated attempts. *pass@k*: the chance that at
least one of *k* attempts succeeds. *pass^k*: the chance that all *k* succeed.
[Chapter 12](12-batches-and-analytics.md#consistency-passk-and-passk).

**Permission** — What a role may do. Two separate sets exist: what *you* may do in the platform
([chapter 14](14-admin-and-settings.md#roles)), and what the *acting user* may do inside a gym.

**PostgreSQL** — A database system. The platform keeps its own records in one. Gyms use SQLite.
[Chapter 4](04-databases.md#about-postgresql).

**Principal** — See *Acting user*.

**Project (client)** — The work for one client: a name, the client, and batches of tasks.
[Client projects](19-projects.md).

**Project (SFT)** — A collection of training conversations that belong together, with guidelines and settings.
[Training data](18-training-data.md#projects).

**Prompt** — The text given to a model: the system message (standing instructions) and the user prompt
(the request).

**Provider** — The company or program that serves a model: Anthropic, OpenAI, Google, Ollama, or any
service that speaks the OpenAI format. [Chapter 6](06-models.md).

## R

**ReAct** — A way of using tools with models that lack native tool calling: the model writes its tool
request as plain text in an agreed form. [Chapter 6](06-models.md#tool-calling-auto-native-or-react).

**Read-only tool** — A tool that only looks things up and cannot change the database.

**Reset** — To return a database to its original state. Resetting a *seed database* rebuilds the original
from its seed file; resetting a *session* gives that session a fresh copy.
[Chapter 4](04-databases.md#resetting-a-database).

**Retention** — How long working databases are kept before the clean-up removes them.

**Review** — Two things. An examination of a *task*: automatic checks and, if you like, the opinion of a model;
every review is kept with the task ([chapter 10](10-task-reviews.md)). And the reading of a *training
conversation* by a second person, who approves, returns or rejects it ([review](18-training-data.md#review)).

**Reviewer** — The role of a person who reviews the training conversations of others.
[Training data](18-training-data.md#who-can-do-what).

**Reward** — The number a run earns: the verifiers' score, plus any reward shaping.
[Chapter 9](09-verifiers.md#from-verifiers-to-a-result).

**Reward shaping** — Optional small penalties for clumsy behaviour during a run, such as malformed or
forbidden tool calls. Off by default. [Chapter 9](09-verifiers.md#reward-shaping).

**RL (reinforcement learning)** — A way of training AI by letting it act and rewarding good outcomes. The
platform supplies the two things this needs: an environment to act in and a trustworthy reward.

**Role** — *viewer*, *researcher* or *admin*, and for training data *annotator* or *reviewer*: what an account
may do.
[Chapter 14](14-admin-and-settings.md#roles).

**Rollout** — Many runs started together: several tasks, models and attempts. Shown under **Rollouts** in
the menu; also called a *batch*. [Chapter 12](12-batches-and-analytics.md).

**Run** — One model attempting one task once. [Chapter 11](11-runs.md).

## S

**Rubric** — The criteria a reviewer scores a training conversation against. Set per project.
[Training data](18-training-data.md#the-rubric).

**Safety tag** — A label that says what a training example is about: the kind of risk, what the assistant
should do, and marks on single turns. [Training data](18-training-data.md#safety-tags).

**Sample arguments** — Values for a tool's inputs that the platform looks up in the data and tries out, so that a
call works as it stands. [Chapter 5](05-tools.md#2-run-a-tool).

**Sandbox** — The locked-down containers in which code from uploaded gyms and Python verifiers runs: no
network, no access to your files, limited time and memory. [Chapter 15](15-security.md).

**Schema** — The layout of a database: its tables, their columns and how they are linked.

**Scripted model** — A testing-only "model" that replays a fixed list of tool calls. It costs nothing and
is used to check that tasks and gyms work. Its runs are labelled and left out of statistics.
[Chapter 6](06-models.md#the-scripted-model).

**SFT** — "Supervised fine-tuning": teaching a model by showing it examples of the job done well. On this
platform, the part where people write those examples. [Training data](18-training-data.md).

**Seed (number)** — A number that fixes any randomness inside an episode, so that it can be repeated
exactly. Not to be confused with a *seed database*.

**Seed database** — A complete starting set of data for a gym. A gym can have several; adding one means
uploading a file that fits the gym's schema. [Chapter 4](04-databases.md#seed-databases).

**Session** — In the Tool Explorer, a private working copy of a gym's database for trying tools by hand
([chapter 5](05-tools.md#trying-a-tool-by-hand)). In the chat, one conversation with everything that belongs to it
([chapter 7](07-chat.md)).

**Snapshot** — A saved, unchangeable copy of a database at one moment. Used as a starting point for tasks
and kept as the final state of every run. [Chapter 4](04-databases.md#snapshots).

**SQL** — The standard language for asking questions of a database. The SQL console and SQL verifiers use
its read-only part.

**Solo mode** — A project setting for a team of one: an author may review their own conversation, and the
approval is marked *self-reviewed*. [Training data](18-training-data.md#solo-mode).

**Split** — One of the three parts of a dataset: train, validation or test. Related examples are never divided
between them. [Training data](18-training-data.md#datasets).

**SQLite** — A database kept in a single file. Every gym database is one.

**State** — The contents of a database at a given moment.

**Step** — One turn of the agent: the model replies, and any tools it asked for are run.

**Success criteria** — The rule that turns verifier results into "succeeded" or "failed": all required
verifiers passed, a minimum score, or both. [Chapter 9](09-verifiers.md#from-verifiers-to-a-result).

**System message** — The standing instructions an agent receives before the request.
[Chapter 8](08-tasks.md#section-d--system-message).

## T

**Table** — One kind of record in a database — customers, orders, tickets — with a column for each piece
of information and a row for each record.

**Task** — A job for an agent, with everything needed to run and judge it: the request, the gym, the
starting data, the limits and the verifiers. [Chapter 8](08-tasks.md).

**Template** — The built, ready-to-copy form of a seed database. Each run's private copy is taken from it.

**Thinking** — In a training conversation, text in which the assistant reasons before it answers. Written as an
example by the author; not a recording of what goes on inside a model.
[Training data](18-training-data.md#thinking-mode).

**Token** — The unit in which models measure text; roughly three-quarters of an English word. Limits and
prices are counted in tokens. [Chapter 6](06-models.md#tokens-and-cost).

**Tool** — One action available in a gym, such as "look up a customer" or "issue a refund". An agent can
act only through tools. [Chapter 5](05-tools.md).

**Tool call** — One use of a tool: its name plus the inputs.

**Tool Explorer** — The page for trying tools by hand in a session.
[Chapter 5](05-tools.md#trying-a-tool-by-hand).

**Tool test** — A small automatic check that a tool behaves as it should: a call, and what is expected
back. [Chapter 5](05-tools.md#testing-the-tools-against-a-database).

**Trajectory** — The complete, ordered record of a run or a chat: every message, tool call and result
([chapter 11](11-runs.md)). Under **SFT**, one training conversation written by a person
([training data](18-training-data.md#the-workspace)).

**Turn** — One step of a conversation: something the user says, or something the assistant says or does.

**Truncated** — Ended by a limit rather than by a final answer. A truncated run is still evaluated.

## U

**Uploaded gym** — A gym added through the browser as a package. Its code runs only in the sandbox.

## V

**Validated** — A task that passed validation and is safe to measure with.

**Validation** — For a *task*: the proof that it can be solved, is not already solved, and gives the same
result twice ([chapter 8](08-tasks.md#validation-proving-a-task-is-sound)). For a *gym*: the full check
of its package before activation ([chapter 13](13-building-a-gym.md#uploading-a-gym-through-the-browser)).

**Verifier** — One automatic check on the final database (or on the trajectory) that decides part of a
run's result. [Chapter 9](09-verifiers.md).

**Version** — A numbered edition of a gym, written *major.minor.patch* (`1.0.0`). Results always record
the version they were obtained on.

## W

**Worker** — The part of the platform that carries out queued work: runs, chats, reviews, rollouts and validations.

**Working copy** — In the task form, the private copy of the starting database on which you solve the task.
[Chapter 8](08-tasks.md#section-h--golden-solution).

**Working database** — The private copy of a database that one run or session reads and changes.
