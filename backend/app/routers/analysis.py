from fastapi import APIRouter

from app.database import get_db
from app.models.execution import ImpactRequest, ImpactResponse, RootCauseResponse
from app.services.impact_analysis import get_impact
from app.services.root_cause import get_root_cause

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.post("/impact")
async def impact_analysis(req: ImpactRequest):
    db = await get_db()
    try:
        result = await get_impact(db, table_id=req.table_id, column_id=req.column_id, max_depth=req.max_depth)
    finally:
        await db.close()
    return result


@router.post("/root-cause")
async def root_cause_analysis(req: ImpactRequest):
    db = await get_db()
    try:
        result = await get_root_cause(db, table_id=req.table_id, column_id=req.column_id, max_depth=req.max_depth)
    finally:
        await db.close()
    return result
