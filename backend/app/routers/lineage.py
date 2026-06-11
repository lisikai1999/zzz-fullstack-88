from fastapi import APIRouter, Query

from app.database import get_db
from app.models.lineage import ParseRequest, ParseResponse, ParsedLineage as ParsedLineageModel, ColumnMapping as ColumnMappingModel
from app.services.sql_parser import parse_sql_lineage
from app.services.lineage_graph import store_parsed_lineage, get_full_graph, get_table_upstream, get_table_downstream

router = APIRouter(prefix="/api/lineage", tags=["lineage"])


@router.post("/parse", response_model=ParseResponse)
async def parse_sql(req: ParseRequest):
    parsed = parse_sql_lineage(req.sql, dialect=req.dialect)

    db = await get_db()
    try:
        stats = await store_parsed_lineage(db, req.sql, parsed)
    finally:
        await db.close()

    statements = []
    for p in parsed:
        statements.append(ParsedLineageModel(
            source_tables=p.source_tables,
            target_table=p.target_table,
            column_mappings=[
                ColumnMappingModel(
                    source_table=m.source_table,
                    source_column=m.source_column,
                    target_table=m.target_table,
                    target_column=m.target_column,
                    transformation=m.transformation,
                ) for m in p.column_mappings
            ],
            statement_type=p.statement_type,
        ))

    return ParseResponse(
        statements=statements,
        tables_created=stats["tables_created"],
        edges_created=stats["edges_created"],
    )


@router.get("/graph")
async def lineage_graph(level: str = Query("table", regex="^(table|column)$")):
    db = await get_db()
    try:
        graph = await get_full_graph(db, level=level)
    finally:
        await db.close()
    return graph


@router.get("/tables")
async def list_tables():
    db = await get_db()
    try:
        cursor = await db.execute("SELECT id, schema_name, table_name, table_type, created_at FROM lineage_tables ORDER BY table_name")
        rows = await cursor.fetchall()
    finally:
        await db.close()
    return [{"id": r[0], "schema_name": r[1], "table_name": r[2], "table_type": r[3], "created_at": r[4]} for r in rows]


@router.get("/tables/{table_id}")
async def get_table(table_id: int):
    db = await get_db()
    try:
        cursor = await db.execute("SELECT id, schema_name, table_name, table_type FROM lineage_tables WHERE id = ?", (table_id,))
        table = await cursor.fetchone()
        if not table:
            return {"error": "not found"}

        cursor = await db.execute("SELECT id, column_name, data_type FROM lineage_columns WHERE table_id = ? ORDER BY ordinal_position", (table_id,))
        columns = await cursor.fetchall()
    finally:
        await db.close()

    return {
        "id": table[0], "schema_name": table[1], "table_name": table[2], "table_type": table[3],
        "columns": [{"id": c[0], "column_name": c[1], "data_type": c[2]} for c in columns],
    }


@router.get("/tables/{table_id}/upstream")
async def table_upstream(table_id: int, depth: int = Query(3, ge=1, le=20)):
    db = await get_db()
    try:
        result = await get_table_upstream(db, table_id, depth)
    finally:
        await db.close()
    return result


@router.get("/tables/{table_id}/downstream")
async def table_downstream(table_id: int, depth: int = Query(3, ge=1, le=20)):
    db = await get_db()
    try:
        result = await get_table_downstream(db, table_id, depth)
    finally:
        await db.close()
    return result
