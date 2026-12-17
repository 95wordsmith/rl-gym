"""Chat sessions (D-69): settings, conversation, database copy. Everybody signed in may read; the owner changes."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.chat_mgmt import service as chat
from rlgym_platform.context import PlatformContext
from rlgym_platform.models import ChatSession, User

from ..deps import get_platform, limited, log_action, researcher, viewer
from ..sse import format_event, last_event_id, sse_response

router = APIRouter(prefix="/chat/sessions", tags=["chat"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SessionBody(Payload):
    name: str = Field("", max_length=200)
    #: ``ChatSettings``; only ``model_id`` and ``gym`` are required.
    settings: dict[str, Any]
    #: Sent right after the session was created.
    message: str | None = None


class ChangeBody(Payload):
    name: str | None = Field(None, max_length=200)
    settings: dict[str, Any] | None = None
    #: Needed when the new settings mean another environment and there is a conversation already.
    start_over: bool = False


class MessageBody(Payload):
    content: str


class ResetBody(Payload):
    database: bool = False
    settings: bool = False
    conversation: bool = False


async def _answer(platform: PlatformContext, row: ChatSession) -> None:
    await platform.queue.enqueue("execute_chat_turn", row.id, row.turns)
    await chat.notify(platform, row.id)


@router.get("", summary="Chat sessions, the latest conversation first")
async def list_sessions(
    mine: bool = True,
    q: str | None = Query(None, max_length=200),
    gym_id: str | None = None,
    limit: int = Query(200, ge=1, le=500),
    actor: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await chat.list_sessions(session, actor, mine=mine, q=q, gym_id=gym_id, limit=limit)}


@router.post("", status_code=201, summary="Create a session with a database copy of its own, and optionally send the first message")
async def create_session(body: SessionBody, request: Request, actor: User = Depends(limited("chat")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await chat.create(platform, session, actor, body.settings, name=body.name)
        if body.message and body.message.strip():
            row = await chat.send(session, actor, row.id, body.message)
        await log_action(session, request, "chat.create", actor=actor, target_type="chat", target_id=row.id, detail={"gym": row.gym_id})
        data = await chat.detail(platform, session, actor, row.id)
    if row.status == "queued":
        await _answer(platform, row)
    return data


@router.get("/{session_id}", summary="One session: settings, environment, counters")
async def get_session(session_id: str, actor: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await chat.detail(platform, session, actor, session_id)


@router.patch("/{session_id}", summary="Rename a session or change its settings")
async def change_session(
    session_id: str, body: ChangeBody, actor: User = Depends(limited("chat")), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await chat.change(platform, session, actor, session_id, name=body.name, settings=body.settings, start_over=body.start_over)
        data = await chat.detail(platform, session, actor, session_id)
    await chat.notify(platform, session_id)
    return data


@router.delete("/{session_id}", status_code=204, summary="Delete a session with its conversation and its database copy")
async def delete_session(session_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> Response:
    async with platform.session() as session:
        await chat.remove(platform, session, actor, session_id)
        await log_action(session, request, "chat.delete", actor=actor, target_type="chat", target_id=session_id)
    return Response(status_code=204)


@router.post("/{session_id}/duplicate", status_code=201, summary="A new session with the same settings and an untouched database")
async def duplicate_session(session_id: str, actor: User = Depends(limited("chat")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await chat.duplicate(platform, session, actor, session_id)
        return await chat.detail(platform, session, actor, row.id)


@router.post("/{session_id}/messages", status_code=202, summary="Send a message; the model answers in the background")
async def send_message(session_id: str, body: MessageBody, actor: User = Depends(limited("chat")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await chat.send(session, actor, session_id, body.content)
        data = await chat.detail(platform, session, actor, session_id)
    await _answer(platform, row)
    return data


@router.post("/{session_id}/continue", status_code=202, summary="Let the model go on after a limit, a stop or an error")
async def continue_session(session_id: str, actor: User = Depends(limited("chat")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await chat.resume(session, actor, session_id)
        data = await chat.detail(platform, session, actor, session_id)
    await _answer(platform, row)
    return data


@router.post("/{session_id}/stop", summary="Stop the answer that is being written")
async def stop_session(session_id: str, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        await chat.stop(session, actor, session_id)
        data = await chat.detail(platform, session, actor, session_id)
    await chat.notify(platform, session_id)
    return data


@router.post("/{session_id}/reset", summary="Reset the database, the settings or the conversation, in any combination")
async def reset_session(
    session_id: str, body: ResetBody, request: Request, actor: User = Depends(limited("chat")), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await chat.reset(
            platform, session, actor, session_id, database=body.database, settings=body.settings, conversation=body.conversation
        )
        await log_action(session, request, "chat.reset", actor=actor, target_type="chat", target_id=session_id, detail=body.model_dump())
        data = await chat.detail(platform, session, actor, session_id)
    await chat.notify(platform, session_id)
    return data


@router.get("/{session_id}/events", summary="Recorded events after a sequence number")
async def session_events(
    session_id: str,
    after: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=5000),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await chat.get_session(session, session_id)
        events = await chat.events_after(session, session_id, after, limit)
        return {"items": events, "last_seq": row.last_seq, "status": row.status}


@router.get("/{session_id}/stream", summary="Live events of the answer being written (Server-Sent Events)")
async def stream_session(
    session_id: str, request: Request, after: int | None = Query(None, ge=0), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)
) -> StreamingResponse:
    async with platform.session() as session:
        await chat.get_session(session, session_id)  # 404 before the stream opens
    start = last_event_id(request, after)

    async def generate() -> AsyncIterator[str]:
        yield format_event(comment="stream open", retry_ms=3000)
        async for item in chat.stream(platform, session_id, start):
            kind = item["kind"]
            if kind == "event":
                yield format_event(event="step", data=item["event"], event_id=item["seq"])
            elif kind == "status":
                yield format_event(event="status", data=jsonable_encoder(item["session"]))
            elif kind == "ping":
                yield format_event(comment="ping")
            elif kind == "end":
                yield format_event(event="end", data={key: value for key, value in item.items() if key != "kind"})

    return sse_response(generate())


@router.get("/{session_id}/context", summary="What the model sees: assembled instructions, tools and history")
async def session_context(session_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await chat.seen_by_the_model(platform, session, session_id)


@router.get("/{session_id}/export", summary="Download the complete session as JSON")
async def export_session(session_id: str, actor: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> Response:
    async with platform.session() as session:
        payload = jsonable_encoder(await chat.export(platform, session, actor, session_id))
    headers = {"Content-Disposition": f'attachment; filename="chat-{session_id}.json"'}
    return Response(json.dumps(payload, indent=2, ensure_ascii=False), media_type="application/json", headers=headers)
