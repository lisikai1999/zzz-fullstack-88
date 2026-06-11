from __future__ import annotations

import aiosqlite

from app.utils.graph_algorithms import bfs_forward, bfs_backward, build_adjacency


async def get_impact(db: aiosqlite.Connection, table_id: int | None = None, column_id: int | None = None, max_depth: int = 10) -> dict:
    if column_id:
        return await _column_impact(db, column_id, max_depth)
    if table_id:
        return await _table_impact(db, table_id, max_depth)
    return {"source": "", "affected": [], "affected_pipelines": []}


async def _table_impact(db: aiosqlite.Connection, table_id: int, max_depth: int) -> dict:
    cursor = await db.execute("SELECT table_name FROM lineage_tables WHERE id = ?", (table_id,))
    row = await cursor.fetchone()
    source_name = row[0] if row else ""

    cursor = await db.execute("SELECT source_table_id, target_table_id FROM lineage_table_edges")
    edges = [(r[0], r[1]) async for r in cursor]
    adj, _ = build_adjacency(edges)

    downstream = bfs_forward(adj, table_id, max_depth)

    affected = []
    for node_id, depth in downstream:
        cursor = await db.execute("SELECT table_name FROM lineage_tables WHERE id = ?", (node_id,))
        r = await cursor.fetchone()
        if r:
            affected.append({"id": node_id, "name": r[0], "depth": depth, "item_type": "table"})

    affected_pipelines = await _find_affected_pipelines(db, [a["name"] for a in affected] + [source_name])

    return {"source": source_name, "affected": affected, "affected_pipelines": affected_pipelines}


async def _column_impact(db: aiosqlite.Connection, column_id: int, max_depth: int) -> dict:
    cursor = await db.execute(
        "SELECT c.column_name, t.table_name FROM lineage_columns c JOIN lineage_tables t ON c.table_id = t.id WHERE c.id = ?",
        (column_id,)
    )
    row = await cursor.fetchone()
    source_name = f"{row[1]}.{row[0]}" if row else ""

    cursor = await db.execute("SELECT source_column_id, target_column_id FROM lineage_column_edges")
    edges = [(r[0], r[1]) async for r in cursor]
    adj, _ = build_adjacency(edges)

    downstream = bfs_forward(adj, column_id, max_depth)

    affected = []
    for node_id, depth in downstream:
        cursor = await db.execute(
            "SELECT c.column_name, t.table_name FROM lineage_columns c JOIN lineage_tables t ON c.table_id = t.id WHERE c.id = ?",
            (node_id,)
        )
        r = await cursor.fetchone()
        if r:
            affected.append({"id": node_id, "name": f"{r[1]}.{r[0]}", "depth": depth, "item_type": "column"})

    return {"source": source_name, "affected": affected, "affected_pipelines": []}


async def _find_affected_pipelines(db: aiosqlite.Connection, table_names: list[str]) -> list[dict]:
    if not table_names:
        return []
    placeholders = ",".join("?" * len(table_names))
    cursor = await db.execute(
        f"SELECT DISTINCT p.id, p.name FROM pipelines p "
        f"JOIN pipeline_nodes pn ON pn.pipeline_id = p.id "
        f"WHERE pn.config LIKE '%' || ? || '%'"
        + "".join(f" OR pn.config LIKE '%' || ? || '%'" for _ in table_names[1:]),
        table_names,
    )
    return [{"id": r[0], "name": r[1]} async for r in cursor]
