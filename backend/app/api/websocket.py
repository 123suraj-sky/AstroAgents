"""Replay and stream ordered, durable progress events over WebSocket."""

import asyncio
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool

from app.schemas.research import Status

router = APIRouter()


@router.websocket("/api/investigations/{investigation_id}/events")
async def investigation_events(
    websocket: WebSocket,
    investigation_id: UUID,
    after: Annotated[int, Query(ge=0, le=2147483647)] = 0,
) -> None:
    await websocket.accept()
    store = websocket.app.state.store
    if store is None:
        await websocket.close(code=1013, reason="Investigation storage is unavailable")
        return
    try:
        status = await run_in_threadpool(store.get_status, investigation_id)
        if status is None:
            await websocket.close(code=4404, reason="Investigation does not exist")
            return
        if after > status.last_sequence:
            await websocket.close(
                code=4400, reason="Progress cursor is beyond the latest event"
            )
            return

        while True:
            events = await run_in_threadpool(
                store.events_after, investigation_id, after
            )
            for event in events:
                await websocket.send_json(event.model_dump(mode="json"))
                after = event.sequence
            status = await run_in_threadpool(store.get_status, investigation_id)
            if (
                status.status in (Status.COMPLETED, Status.FAILED)
                and after >= status.last_sequence
            ):
                await websocket.close()
                return
            if len(events) < 100:
                try:
                    message = await asyncio.wait_for(websocket.receive(), timeout=0.2)
                except asyncio.TimeoutError:
                    continue
                if message["type"] == "websocket.disconnect":
                    return
    except WebSocketDisconnect:
        return
    except psycopg.Error:
        await websocket.close(code=1013, reason="Investigation storage is unavailable")
