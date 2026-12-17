"""Assembly of the agent's instructions (spec §7.4).

assembled = task system message + environment facts + acting-principal context + gym instructions
+ completion protocol. The user prompt always stays a separate message.
"""

from __future__ import annotations

from typing import Any

from rlgym_core import SUBMIT_FINAL_ANSWER_TOOL, EpisodeConfig, GymManifest, TaskDefinition


def episode_config_for(task: TaskDefinition, *, validate_outputs: bool = False) -> EpisodeConfig:
    """Map a task definition onto the environment's per-episode configuration."""
    return EpisodeConfig(
        user_prompt=task.user_prompt,
        initial_time=task.episode.initial_time,
        acting_principal_override=task.acting_principal_override,
        limits=task.limits,
        tool_policy=task.tool_policy,
        shaping=task.reward.shaping,
        enable_submit_tool=not task.stop_on_completion,
        validate_outputs=validate_outputs,
        # The agent loop counts agent turns itself (D-15).
        enforce_step_limit=False,
    )


def assemble_system_message(
    system_message: str,
    *,
    manifest: GymManifest,
    instructions: str,
    principal: dict[str, Any],
    current_time: str,
    writes_allowed: bool = True,
    submit_tool_enabled: bool = False,
    conversation: bool = False,
) -> str:
    sections: list[str] = []
    if system_message.strip():
        sections.append(system_message.strip())

    env_lines = [
        "# Environment",
        f"You are operating inside the simulated environment \"{manifest.name}\" ({manifest.id}@{manifest.version}).",
        f"Current date and time in the environment: {current_time} (UTC).",
        "You can only observe and change the environment through the provided tools.",
    ]
    if not writes_allowed:
        env_lines.append(f"This {'conversation' if conversation else 'task'} is read-only: tools that modify state are disabled.")
    sections.append("\n".join(env_lines))

    who = principal.get("name") or principal.get("user_id")
    identity = [
        "# Who you are",
        f"You are acting as {who} (id: {principal.get('user_id')}), role: {principal.get('role') or 'n/a'}.",
    ]
    for key, label in (("email", "Email"), ("title", "Title"), ("team", "Team"), ("department", "Department")):
        if principal.get(key):
            identity.append(f"{label}: {principal[key]}")
    identity.append("Your permissions are enforced by the tools; a PERMISSION_DENIED result means your role may not do that.")
    sections.append("\n".join(identity))

    if instructions.strip():
        sections.append("# Environment instructions\n" + instructions.strip())

    if conversation:
        sections.append(
            "# Conversation\n"
            "Work with the tools until you can answer, then reply without calling a tool. The person may write again "
            "afterwards: the conversation goes on in the same environment, with every change you have made so far."
        )
        return "\n\n".join(sections)
    if submit_tool_enabled:
        done = (
            f"When the task is fully complete, call the `{SUBMIT_FINAL_ANSWER_TOOL}` tool with a short summary. "
            "A message without a tool call does not end the task."
        )
    else:
        done = "When the task is fully complete, reply with a short final message and do not call any tool in that reply."
    sections.append("# Finishing\n" + done)
    return "\n\n".join(sections)
