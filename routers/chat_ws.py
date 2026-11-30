"""Authenticated WebSocket connections for student conversations."""

import asyncio
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from services.chat_live import chat_live_hub
from services.chat_socket_access import chat_socket_access_allowed
from services.chat_socket_auth import (
    ChatSocketAuthenticationError,
    authenticate_chat_socket,
)

router = APIRouter(prefix="/chats", tags=["student messaging"])

ALLOWED_ORIGINS = frozenset(
    {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
)


@router.websocket("/{conversation_id}/ws")
async def conversation_socket(
    websocket: WebSocket,
    conversation_id: int,
) -> None:
    """Verify browser origin and one-time ticket before chat access."""
    origin = websocket.headers.get("origin")

    if origin not in ALLOWED_ORIGINS:
        await websocket.close(code=1008)
        return

    await websocket.accept()

    try:
        ticket = await asyncio.wait_for(
            websocket.receive_text(),
            timeout=5,
        )

        username, session_id = await run_in_threadpool(
            authenticate_chat_socket,
            ticket,
            conversation_id,
        )

        async def access_allowed() -> bool:
            return await run_in_threadpool(
                chat_socket_access_allowed,
                username,
                session_id,
                conversation_id,
            )

        if not await access_allowed():
            await websocket.close(code=1008)
            return

        await websocket.send_json(
            {
                "type": "connected",
                "conversation_id": conversation_id,
                "username": username,
            }
        )

        await monitor_chat_connection(
            websocket,
            username,
            session_id,
            conversation_id,
        )

    except ChatSocketAuthenticationError:
        await websocket.close(code=1008)
    except TimeoutError:
        await websocket.close(code=1008)
    except WebSocketDisconnect:
        return


async def wait_for_chat_activity(
    websocket: WebSocket,
    queue: asyncio.Queue[dict[str, Any]],
    timeout: float,
) -> tuple[str, dict[str, Any] | None]:
    """Wait for a client message, notification, or timeout."""
    incoming = asyncio.create_task(websocket.receive_text())
    notification = asyncio.create_task(queue.get())
    tasks = {incoming, notification}

    try:
        completed, _ = await asyncio.wait(
            tasks,
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )

        if incoming in completed:
            await incoming
            return "client", None

        if notification in completed:
            return "notification", notification.result()

        return "timeout", None
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def monitor_chat_connection(
    websocket: WebSocket,
    username: str,
    session_id: UUID,
    conversation_id: int,
) -> None:
    """Deliver authorized notifications for a temporary connection."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 30

    queue = chat_live_hub.subscribe(conversation_id)

    async def access_allowed() -> bool:
        return await run_in_threadpool(
            chat_socket_access_allowed,
            username,
            session_id,
            conversation_id,
        )

    try:
        while loop.time() < deadline:
            if not await access_allowed():
                await websocket.close(code=1008)
                return

            remaining = deadline - loop.time()
            if remaining <= 0:
                break

            activity, event = await wait_for_chat_activity(
                websocket,
                queue,
                min(5, remaining),
            )

            if activity == "client":
                await websocket.close(code=1000)
                return

            if activity == "notification" and event is not None:
                if not await access_allowed():
                    await websocket.close(code=1008)
                    return

                await websocket.send_json(event)

        await websocket.close(code=1000)
    finally:
        chat_live_hub.unsubscribe(conversation_id, queue)
