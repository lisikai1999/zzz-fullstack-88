import asyncio
import json

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.database import get_db
from app.services.executor import executor

router = APIRouter(prefix="/api/executions", tags=["executions"])


@router.post("/pipelines/{pipeline_id}/run")
async def trigger_run(pipeline_id: int, triggered_by: str = Query("manual")):
    run_id = await executor.start_run(pipeline_id, triggered_by=triggered_by)
    return {"run_id": run_id, "status": "pending"}


@router.get("")
async def list_runs(pipeline_id: int | None = None, limit: int = Query(50, le=200)):
    db = await get_db()
    try:
        if pipeline_id:
            cursor = await db.execute(
                "SELECT id, pipeline_id, status, triggered_by, started_at, finished_at, created_at "
                "FROM pipeline_runs WHERE pipeline_id = ? ORDER BY id DESC LIMIT ?",
                (pipeline_id, limit),
            )
        else:
            cursor = await db.execute(
                "SELECT id, pipeline_id, status, triggered_by, started_at, finished_at, created_at "
                "FROM pipeline_runs ORDER BY id DESC LIMIT ?",
                (limit,),
            )
        rows = await cursor.fetchall()
    finally:
        await db.close()

    return [
        {"id": r[0], "pipeline_id": r[1], "status": r[2], "triggered_by": r[3],
         "started_at": r[4], "finished_at": r[5], "created_at": r[6]}
        for r in rows
    ]


@router.get("/{run_id}")
async def get_run(run_id: int):
    return await executor.get_run_status(run_id)


@router.post("/{run_id}/cancel")
async def cancel_run(run_id: int):
    await executor.cancel_run(run_id)
    return {"ok": True}


@router.get("/{run_id}/stream")
async def stream_run(run_id: int):
    queue = executor.subscribe(run_id)

    async def event_generator():
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("type") == "run_status" and event.get("status") in ("success", "failed", "cancelled"):
                        break
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
        finally:
            executor.unsubscribe(run_id, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
