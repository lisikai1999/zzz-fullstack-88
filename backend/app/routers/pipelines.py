from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.models.pipeline import PipelineCreate, PipelineUpdate, PipelineLayout
from app.services.pipeline_dag import (
    create_pipeline, get_pipeline, list_pipelines, update_pipeline,
    delete_pipeline, save_layout, validate_pipeline,
)

router = APIRouter(prefix="/api/pipelines", tags=["pipelines"])


@router.get("")
async def list_all():
    db = await get_db()
    try:
        return await list_pipelines(db)
    finally:
        await db.close()


@router.post("")
async def create(req: PipelineCreate):
    db = await get_db()
    try:
        pid = await create_pipeline(db, req.name, req.description, req.schedule)
    finally:
        await db.close()
    return {"id": pid, "name": req.name}


@router.get("/{pipeline_id}")
async def get_one(pipeline_id: int):
    db = await get_db()
    try:
        result = await get_pipeline(db, pipeline_id)
    finally:
        await db.close()
    if not result:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return result


@router.put("/{pipeline_id}")
async def update(pipeline_id: int, req: PipelineUpdate):
    db = await get_db()
    try:
        data = req.model_dump(exclude_none=True)
        await update_pipeline(db, pipeline_id, **data)
        return await get_pipeline(db, pipeline_id)
    finally:
        await db.close()


@router.delete("/{pipeline_id}")
async def delete(pipeline_id: int):
    db = await get_db()
    try:
        await delete_pipeline(db, pipeline_id)
    finally:
        await db.close()
    return {"ok": True}


@router.put("/{pipeline_id}/layout")
async def save_pipeline_layout(pipeline_id: int, layout: PipelineLayout):
    db = await get_db()
    try:
        nodes = [n.model_dump() for n in layout.nodes]
        edges = [e.model_dump() for e in layout.edges]
        await save_layout(db, pipeline_id, nodes, edges)
        return await get_pipeline(db, pipeline_id)
    finally:
        await db.close()


@router.post("/{pipeline_id}/validate")
async def validate(pipeline_id: int):
    db = await get_db()
    try:
        return await validate_pipeline(db, pipeline_id)
    finally:
        await db.close()


@router.post("/{pipeline_id}/triggers")
async def add_trigger(pipeline_id: int, upstream_pipeline_id: int):
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO pipeline_triggers (upstream_pipeline_id, downstream_pipeline_id, trigger_type) VALUES (?, ?, 'on_complete')",
            (upstream_pipeline_id, pipeline_id),
        )
        await db.commit()
    finally:
        await db.close()
    return {"ok": True, "upstream_pipeline_id": upstream_pipeline_id, "downstream_pipeline_id": pipeline_id}


@router.get("/{pipeline_id}/triggers")
async def list_triggers(pipeline_id: int):
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT pt.id, pt.upstream_pipeline_id, p.name as upstream_name, pt.trigger_type "
            "FROM pipeline_triggers pt JOIN pipelines p ON p.id = pt.upstream_pipeline_id "
            "WHERE pt.downstream_pipeline_id = ?",
            (pipeline_id,),
        )
        triggers = [{"id": r[0], "upstream_pipeline_id": r[1], "upstream_name": r[2], "trigger_type": r[3]} async for r in cursor]
    finally:
        await db.close()
    return triggers


@router.delete("/{pipeline_id}/triggers/{trigger_id}")
async def delete_trigger(pipeline_id: int, trigger_id: int):
    db = await get_db()
    try:
        await db.execute("DELETE FROM pipeline_triggers WHERE id = ? AND downstream_pipeline_id = ?", (trigger_id, pipeline_id))
        await db.commit()
    finally:
        await db.close()
    return {"ok": True}
