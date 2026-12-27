# 6. Models

[← Tools](05-tools.md) · [Handbook](README.md) · Next: [Chat →](07-chat.md)

## What a model is, and what an agent is

A **model** is the AI program being tested — a *large language model* such as the ones behind well-known
chat assistants. It reads text and writes text. That is all it does.

An **agent** is a model put to work. The platform turns a model into an agent by running a simple loop:

1. Show the model the request and the list of tools.
2. The model replies. Either it asks for a tool ("call `get_ticket` with `ticket_id` = `T-1107`"), or it
   says it is finished.
3. If it asked for a tool, the platform runs the tool and shows the model the answer. Back to step 2.

The model never touches anything directly. It can only *ask*; the platform decides, runs, and records.

The platform does not contain any models. You connect the ones you want to test, and each connection is
called a **registered model**. You can use it for three things:

| | What the model does | |
|---|---|---|
| **Run** | Solves a task on its own and is judged by the verifiers. | [chapter 11](11-runs.md) |
| **Chat** | Talks with you inside a gym; nothing is judged. | [chapter 7](07-chat.md) |
| **Review** | Reads a task and gives its opinion about it. | [chapter 10](10-task-reviews.md) |

A hosted model costs money in all three.

## Where models can come from

| Provider | What it is | What you need |
|---|---|---|
| **Ollama (local)** | A free program that runs models on your own computer. Nothing leaves your machine and nothing is charged. Speed depends on your hardware. | Ollama installed and running, and a model downloaded in it. No key. |
| **OpenAI** | Hosted models, paid per use. | An API key from the provider. |
| **Anthropic** | Hosted models, paid per use. | An API key from the provider. |
| **Google Gemini** | Hosted models, paid per use. | An API key from the provider. |
| **OpenAI-compatible endpoint** | Any other service — or program on your network — that speaks the same language as OpenAI's interface. Many do. | The address of the service, and a key if it asks for one. |
| **Scripted (testing only)** | Not a model at all — see [below](#the-scripted-model). | Nothing. It is already there. |

> **An API key is not a chat subscription.** A monthly subscription to a chat application (for example a
> "Plus", "Pro" or "Max" plan) lets *you* chat in that application. It does not let a program like this
> platform use the models. For that, the provider issues an **API key** from its developer console, with
> its own pay-per-use billing. The platform cannot use a chat login, and you should never give it one.

## Registering a model

Open **Models** and press **Register model**. You need the *researcher* role.

| Field | What to enter |
|---|---|
| **Provider** | One of the list above. |
| **Display name** | Your own name for it, e.g. *Qwen3 14B (local)*. This is what appears in results. |
| **Model identifier** | The model's exact name as the provider knows it. For Ollama, the models installed on your Ollama server are offered in a list (**Choose an installed model…**). For other providers, type it exactly as their documentation gives it. |
| **API endpoint** | The address of the service. Leave empty for the provider's normal address; required for *OpenAI-compatible endpoint*. |
| **API key** | For hosted providers. See [how keys are protected](#how-your-keys-are-protected). |
| **Tool calling** | How the model asks for tools — see [below](#tool-calling-auto-native-or-react). Leave on **auto**. |
| **Temperature** | How much randomness the model uses. `0` makes it as repeatable as the provider allows; higher values make answers vary more. Empty means the provider's own default. |
| **Max output tokens** | The longest reply the model may write in one turn. |
| **Context window** | How much text the model can keep in view at once, in tokens. Leave it empty for hosted providers. **For an Ollama model, fill it in** — see [Using Ollama](#using-ollama). |
| **Timeout (seconds)** | How long to wait for one reply before giving up. |
| **Input price / Output price per 1M tokens (USD)** | What the provider charges. Optional; used only to [estimate cost](#tokens-and-cost). |
| **Extra provider parameters (JSON)** | Advanced settings passed along with every request, for people who know their provider — e.g. `{"top_p": 0.9}`. |
| **Enabled** | Untick to keep a model registered but stop it being chosen for new runs. |

A **token** is the unit models count text in — roughly three quarters of an English word. "1M tokens" is a
million of them, about 750,000 words.

### Test the connection before saving

Press **Test connection**. The platform makes **one real, tiny request** to the provider and reports:

- whether it got through, and how long it took;
- whether the model can call tools in the provider's built-in way — it is handed a harmless practice tool
  and the test notes whether it used it: *"The model called the probe tool: native tool calling works."*;
- if something is wrong, the provider's own error message — a wrong key, an unknown model name, a setting
  the provider rejects. The key itself is blanked out of any message.

Nothing is invented: if the provider cannot be reached, the test says so. The first test of a local model
can take half a minute, because Ollama has to load the model into memory.

The **Connection** column of the model list shows the result of the latest test, or *not tested*.
**Test** on a row repeats it at any time.

### Using Ollama

1. Install Ollama from its website and start it.
2. Download a model: in a terminal, `ollama pull` followed by the model's name.
3. In the platform: **Models → Register model**, provider **Ollama (local)**, pick the model from the list.
4. **Test connection**, then save.

The platform normally knows how to reach an Ollama running on the same computer; leave **API endpoint**
empty. If the list of installed models is empty and the form
says the Ollama server is not reachable, see [troubleshooting](17-troubleshooting.md#models).

Choose a model that supports tool calling. Small models often struggle with the larger gyms: a gym with 90
tools means 90 descriptions to read before the first move. On an ordinary computer a local model may also be
too slow to finish within a task's time limit; you can
[raise the limit](08-tasks.md#section-g--execution) for such a task.

**Give every Ollama model a context window.** The context window decides how much memory the model takes
on your computer. When the field is empty, the platform does not send a size and Ollama uses its own
default — which on some installations is the largest the model supports. A model whose file is 2 GB can then
occupy more than 15 GB of memory, and a larger one can exhaust the computer. A value of `8192` is a sensible
start: it is enough for a task with a handful of tools. Raise it only as far as the task needs — as a
rough guide, allow 3,000 tokens for the conversation plus 150 to 400 for every tool the task allows,
depending on how detailed the gym's tool descriptions are — and watch your computer's memory when you do.

The **Models** page marks an Ollama model that has none with the label **no context window**, so you can
see at a glance which ones still need it. Chats and reviews are more careful by themselves: for an Ollama model
without a value they use 16,384 tokens.

To see what Ollama currently holds in memory, run `ollama ps` in a terminal; `ollama stop <model>` unloads a
model at once.

## Tool calling: auto, native or ReAct

There are two ways a model can ask for a tool.

- **Native.** The provider's interface has a dedicated, structured way to request a tool. This is the most
  reliable, and most current models support it.
- **ReAct.** For models without that, the platform explains a plain-text format in its instructions — the
  model writes which tool it wants and with what inputs, and the platform reads the text. (The name comes
  from "reason, then act".)

**auto**, the default, uses native calling when the model supports it and ReAct otherwise. Force one or the
other only when you are investigating a model's behaviour.

### Gyms with more tools than a provider accepts

A provider can limit how many tools one request may carry. **OpenAI accepts at most 128**, and six gyms
offer more: HiBob (129), Microsoft Teams (145), Amazon (163), Walmart (175), Confluence (212) and Slack
(257). The platform checks this before the model is asked. With more tools than the provider accepts, it
lists the tools in the model's instructions and gives the provider a single function, `call_tool`, through
which the model names the tool it wants and its inputs. The model keeps its native, structured way of
asking, every tool stays usable, and the platform records an ordinary call of the tool that was meant. The
run's configuration shows the reason next to *Tool calling*, and a chat says so at the start of the answer.
A model set to **ReAct** needs none of this, because its tools are always described in the instructions.

The better remedy is usually to **offer fewer tools**. A task or a chat rarely needs all of a large gym:
untick *All tools of the gym* and choose the ones the work needs — the search box above the list finds
them by name, and *Add the shown* ticks everything it found. Fewer tools cost fewer tokens on every step
(Slack's 257 descriptions are about 50,000 tokens each time the model is asked), and a model chooses better
among thirty tools than among several hundred. Other providers state no limit, so the platform sets none for them; a server that
speaks OpenAI's protocol may have one of its own, which shows up as that server's error message.

Either way, a request the platform cannot understand — a tool that does not exist, inputs that do not fit —
is not fatal. The model gets an error explaining what was wrong and can try again. Such stumbles are counted
and shown in the results.

## Tokens and cost

For every run the platform records how many tokens went **in** (everything the model was shown) and came
**out** (everything it wrote). These figures come from the provider.

If you entered prices, each run also shows an **estimated cost**: tokens in × input price + tokens out ×
output price. It is an estimate for comparing models, not an invoice — providers have discounts, minimum
charges and price changes the platform knows nothing about. With no prices entered, cost shows as zero.
Local models cost nothing per token.

## The scripted model

The list always contains one entry marked **Scripted (testing only)**. It is not an AI. When it "runs" a
task, it simply replays the task's reference solution step by step.

It exists for one purpose: checking that the platform itself works — that a task can be run, that tools
execute, that verifiers pass on a correct solution — without needing any model or spending anything. A run
by the scripted model **says nothing about how good any AI is**, so:

- it is labelled wherever it appears;
- it is left out of comparisons and statistics unless an administrator deliberately includes it
  ([chapter 14](14-admin-and-settings.md#platform-and-retention));
- it can only run tasks that have a reference solution.

## How your keys are protected

- A key is **encrypted** before it is stored.
- It is **never shown again** — not to you, not to an administrator. After saving, the form shows only a
  masked hint such as its last few characters.
- It is **never written to logs**, and is blanked out of any error message that would contain it.
- It is sent only to the endpoint of the model it belongs to. If you change a model's provider or endpoint,
  you are asked to enter the key again, so a key cannot be redirected to a different address by editing.
- To replace a key, edit the model and type the new one. To keep it, leave the field empty.

Endpoints must be ordinary `http://` or `https://` addresses, and the addresses cloud providers reserve for a
machine's internal management service are refused. More in [chapter 15](15-security.md).

## Editing and deleting

**Edit** (pencil icon) changes any field. **Delete** removes the model and its stored key.

Neither affects the past: every run keeps a frozen copy of the model's settings as they were when it
started — everything except the key — so an old result still shows exactly how it was produced.

## Common questions

**Do two runs with the same model give the same result?** The platform's side is fully repeatable — same
data, same clock, same tools. The model's side usually is not: most models answer slightly differently each
time, even at temperature 0. That is why the platform can run a task several times and report how
consistent a model is ([chapter 12](12-batches-and-analytics.md#analytics)).

**Does my data go to the provider?** With a hosted provider, yes: the task's request, the tool descriptions
and every tool answer are sent to it, because that is what the model reads. The gyms contain only made-up
data, so nothing private is involved unless you put it there. With Ollama, nothing leaves your computer.

**Can I test a model the list of providers does not mention?** If its service offers an OpenAI-compatible
interface — most do — use **OpenAI-compatible endpoint**.

**Can I compare the same model with different settings?** Yes. Register it twice under different display
names, for example with different temperatures.

Next: [talking to a model in a gym →](07-chat.md)
