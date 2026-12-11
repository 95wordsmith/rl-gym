# Provider payload fixtures

Response bodies that the adapter tests replay through `httpx.MockTransport`. Every file is the JSON
body of one HTTP response. This page says, for each file, where it came from. There are four kinds:

| Label | Meaning |
| --- | --- |
| **live, verbatim** | Byte-identical copy of a body returned by a real server. |
| **live, trimmed** | A real body with fields removed; nothing was added or changed. |
| **derived from live** | A real body with one hand edit, to get a case the local server would not produce. |
| **documentation-derived, not captured live** | Written by hand from the provider's published wire format. No request was sent. |

No API keys for OpenAI, Anthropic or Gemini were available when these were made, so **nothing under
`openai/`, `anthropic/` or `gemini/` was captured live**. Ids, signatures and token counts in those
files are invented placeholders (`call_doc_…`, `toolu_doc_…`, `msg_doc_…`, `doc-response-…`); the
field names and structure follow the documentation listed for each provider.

The live captures were taken on 2026-12-10 from a local Ollama server, version 0.40.11, at
`http://localhost:11434`, with `temperature: 0` and `seed: 7`. Tool requests offered one function,
`get_weather(city: string)`, with the system prompt "You are a helpful assistant. Use the provided
tools to answer." and, unless another prompt is noted, the user message "What is the weather in
Paris right now?". The tool result sent back was
`{"ok": true, "data": {"city": "Paris", "temp_c": 18, "conditions": "sunny"}}`.

## `ollama/` — native API

Requests went to `POST /api/chat` with `stream: false` unless noted.

| File | Kind | How it was obtained |
| --- | --- | --- |
| `chat_single_tool_call.json` | live, verbatim | `llama3.2:latest`, one tool offered, `num_predict: 256`. |
| `chat_after_tool_result.json` | live, verbatim | `llama3.2:latest`, the same conversation continued with the assistant tool call and a `role: "tool"` result. |
| `chat_text.json` | live, verbatim | `llama3.2:latest`, no tools, "Reply with the single word: pong", `num_predict: 32`. |
| `chat_parallel_tool_calls.json` | live, verbatim | `qwen3:14b`, `think: false`, user "Compare the current weather in Paris and in Tokyo.", system prompt extended with "When several lookups are needed, request them all at once.", `num_predict: 512`. |
| `chat_thinking_tool_call.json` | live, verbatim | `qwen3:14b`, `think: true`, one tool offered. Contains `message.thinking`. |
| `error_unknown_model.json` | live, verbatim | HTTP 404 for model `does-not-exist:latest`. |
| `error_think_unsupported.json` | live, verbatim | HTTP 400 for `llama3.2:latest` with `think: true`. |
| `error_bad_request.json` | live, verbatim | HTTP 400 for a request whose `messages` was a string. |
| `show_unknown_model.json` | live, verbatim | `POST /api/show`, HTTP 404 for model `does-not-exist:latest`. |
| `tags.json` | live, trimmed | `GET /api/tags`, reduced to three models: `llama3.2:latest`, `qwen3:14b`, `qwen3-coder:30b`. |
| `show_llama3.2.json` | live, trimmed | `POST /api/show` for `llama3.2:latest`. Removed: `license`, `modelfile` (it holds a local file path), `template`, and the list-valued `model_info` entries (tokenizer vocabulary). |
| `show_qwen3_14b.json` | live, trimmed | `POST /api/show` for `qwen3:14b`, trimmed the same way. |
| `show_without_tools.json` | derived from live | `show_llama3.2.json` with `capabilities` set to `["completion"]`. Every locally installed model supports tools, so this case could not be captured. |
| `show_legacy_no_capabilities.json` | derived from live | `show_llama3.2.json` with `capabilities` removed, as older Ollama servers answer. |
| `chat_malformed_arguments.json` | derived from live | `chat_single_tool_call.json` with `arguments` replaced by the string `{"city": "Paris"` (cut-off JSON). |
| `chat_tool_call_without_id.json` | derived from live | `chat_single_tool_call.json` with the tool call's `id` removed, as older Ollama servers answer. |
| `chat_usage_absent.json` | derived from live | `chat_text.json` with `prompt_eval_count`, `eval_count` and the related duration fields removed. |
| `error_tools_unsupported.json` | derived from live | Not captured. Modelled on the wording of `error_think_unsupported.json` ("… does not support tools"); the exact message of a real server may differ. |

## `openai_compatible/` — OpenAI Chat Completions format

The live files come from Ollama's OpenAI-compatible endpoint, `POST /v1/chat/completions`, the only
server speaking this format that was reachable without a key.

| File | Kind | How it was obtained |
| --- | --- | --- |
| `chat_single_tool_call.json` | live, verbatim | `llama3.2:latest`, one tool offered, `max_tokens: 256`. |
| `chat_after_tool_result.json` | live, verbatim | `llama3.2:latest`, the conversation continued with the tool call and a `role: "tool"` result. |
| `chat_text.json` | live, verbatim | `llama3.2:latest`, no tools, "Reply with the single word: pong", `max_tokens: 32`. |
| `chat_parallel_tool_calls.json` | live, verbatim | `qwen3:14b`, `reasoning_effort: "none"`, the same Paris/Tokyo prompts as the native capture, `max_tokens: 512`. |
| `chat_reasoning_tool_call.json` | live, verbatim | `qwen3:14b`, one tool offered. Contains `message.reasoning`. |
| `error_unknown_model.json` | live, verbatim | HTTP 404 for model `does-not-exist:latest`. |
| `chat_malformed_arguments.json` | derived from live | `chat_single_tool_call.json` with the `arguments` string cut to `{"city":"Par`. |
| `chat_usage_absent.json` | derived from live | `chat_text.json` with `usage` removed. |
| `error_tools_unsupported.json` | derived from live | Not captured. The live error object shape with the message "… does not support tools". |
| `chat_reasoning_details.json` | documentation-derived, not captured live | OpenRouter's documented `reasoning` / `reasoning_details` response shape (https://openrouter.ai/docs/use-cases/reasoning-tokens). |
| `error_422_extra_field.json` | documentation-derived, not captured live | FastAPI/pydantic validation error (`detail[].loc` = `["body", "seed"]`), as vLLM-style servers reject unknown fields. |

## `openai/` — documentation-derived, not captured live

Sources: https://developers.openai.com/api/reference/resources/chat,
https://developers.openai.com/api/docs/guides/function-calling,
https://developers.openai.com/api/docs/guides/error-codes.

| File | What it represents |
| --- | --- |
| `chat_single_tool_call.json` | One `tool_calls` entry, `finish_reason: "tool_calls"`, `content: null`. |
| `chat_parallel_tool_calls.json` | Two `tool_calls` entries in one assistant message. |
| `chat_text.json` | Plain text answer, `finish_reason: "stop"`. |
| `chat_malformed_arguments.json` | `arguments` string cut off by the token limit, `finish_reason: "length"`. |
| `chat_usage_absent.json` | A response without the `usage` object. |
| `chat_refusal.json` | `message.refusal` set and `content: null`. |
| `error_400_invalid_request.json` | `invalid_request_error` for a bad function schema. |
| `error_400_unsupported_max_tokens.json` | `param: "max_tokens"`, `code: "unsupported_parameter"` (reasoning models require `max_completion_tokens`). |
| `error_400_unsupported_temperature.json` | `param: "temperature"`, `code: "unsupported_value"`. |
| `error_401_invalid_api_key.json` | `code: "invalid_api_key"`. The message contains no key. |
| `error_404_model_not_found.json` | `code: "model_not_found"`. |
| `error_429_rate_limit.json` | `code: "rate_limit_exceeded"`. |
| `error_500_server_error.json` | `type: "server_error"`. |

## `anthropic/` — documentation-derived, not captured live

Source: the Claude API reference for the Messages API (raw HTTP), including its material on tool
use, extended thinking, API versions and errors (https://platform.claude.com/docs/en/api/messages,
https://platform.claude.com/docs/en/api/versioning).

| File | What it represents |
| --- | --- |
| `message_single_tool_use.json` | A `text` block followed by one `tool_use` block, `stop_reason: "tool_use"`. |
| `message_parallel_tool_use.json` | Two `tool_use` blocks in one message. |
| `message_text.json` | Plain text answer, `stop_reason: "end_turn"`. |
| `message_thinking_tool_use.json` | `thinking` (with `signature`), `redacted_thinking`, `text` and `tool_use` blocks; usage with cache creation and cache read counters. The signature and redacted data are placeholders, not real signed values. |
| `message_omitted_thinking_tool_use.json` | A `thinking` block with empty text and a signature (thinking display omitted). |
| `message_usage_absent.json` | A response without the `usage` object. |
| `message_malformed_input.json` | A `tool_use` block whose `input` is a string instead of an object, `stop_reason: "max_tokens"`. |
| `error_400_invalid_request.json` | `invalid_request_error`. |
| `error_401_authentication.json` | `authentication_error`. |
| `error_404_not_found.json` | `not_found_error`. |
| `error_429_rate_limit.json` | `rate_limit_error`. |
| `error_500_api_error.json` | `api_error`. |
| `error_529_overloaded.json` | `overloaded_error`. |

## `gemini/` — documentation-derived, not captured live

Sources: https://aistudio.google.com/api-reference/generate-content and the function calling,
thinking, thought signature and API error guides under https://aistudio.google.com/docs/.

| File | What it represents |
| --- | --- |
| `generate_single_function_call.json` | One `functionCall` part, `finishReason: "STOP"`. |
| `generate_parallel_function_calls.json` | Two `functionCall` parts with provider ids; `thoughtSignature` on the first; `thoughtsTokenCount` in the usage. The signature is a placeholder. |
| `generate_text.json` | Plain text answer. |
| `generate_thought_summary_function_call.json` | A `thought: true` text part followed by a signed `functionCall` part. |
| `generate_malformed_function_call.json` | `finishReason: "MALFORMED_FUNCTION_CALL"` with a `finishMessage` and no content. |
| `generate_malformed_args.json` | A `functionCall` whose `args` is a string instead of an object. |
| `generate_usage_absent.json` | A response without `usageMetadata`. |
| `generate_prompt_blocked.json` | No candidates; `promptFeedback.blockReason: "SAFETY"`. |
| `error_400_api_key_invalid.json` | `INVALID_ARGUMENT` with `details[].reason: "API_KEY_INVALID"`. |
| `error_400_invalid_argument.json` | `INVALID_ARGUMENT`. |
| `error_404_model_not_found.json` | `NOT_FOUND`. |
| `error_429_resource_exhausted.json` | `RESOURCE_EXHAUSTED`. |
| `error_500_internal.json` | `INTERNAL`. |
