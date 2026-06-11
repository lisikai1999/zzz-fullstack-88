from __future__ import annotations

import aiosqlite

from app.utils.graph_algorithms import bfs_backward, build_adjacency


async def get_root_cause(db: aiosqlite.Connection, table_id: int | None = None, column_id: int | None = None, max_depth: int = 10) -> dict:
    if column_id:
        return await _column_root_cause(db, column_id, max_depth)
    if table_id:
        return await _table_root_cause(db, table_id, max_depth)
    return {"target": "", "upstream": []}


async def _table_root_cause(db: aiosqlite.Connection, table_id: int, max_depth: int) -> dict:
    cursor = await db.execute("SELECT table_name FROM lineage_tables WHERE id = ?", (table_id,))
    row = await cursor.fetchone()
    target_name = row[0] if row else ""

    cursor = await db.execute("SELECT source_table_id, target_table_id FROM lineage_table_edges")
    edges = [(r[0], r[1]) async for r in cursor]
    _, rev_adj = build_adjacency(edges)

    upstream = bfs_backward(rev_adj, table_id, max_depth)

    items = []
    for node_id, depth in upstream:
        cursor = await db.execute("SELECT table_name FROM lineage_tables WHERE id = ?", (node_id,))
        r = await cursor.fetchone()
        if r:
            items.append({"id": node_id, "name": r[0], "depth": depth, "item_type": "table"})

    return {"target": target_name, "upstream": items}


async def _column_root_cause(db: aiosqlite.Connection, column_id: int, max_depth: int) -> dict:
    cursor = await db.execute(
        "SELECT c.column_name, t.table_name FROM lineage_columns c JOIN lineage_tables t ON c.table_id = t.id WHERE c.id = ?",
        (column_id,)
    )
    row = await cursor.fetchone()
    target_name = f"{row[1]}.{row[0]}" if row else ""

    cursor = await db.execute("SELECT source_column_id, target_column_id FROM lineage_column_edges")
    edges = [(r[0], r[1]) async for r in cursor]
    _, rev_adj = build_adjacency(edges)

    upstream = bfs_backward(rev_adj, column_id, max_depth)

    items = []
    for node_id, depth in upstream:
        cursor = await db.execute(
            "SELECT c.column_name, t.table_name FROM lineage_columns c JOIN lineage_tables t ON c.table_id = t.id WHERE c.id = ?",
            (node_id,)
        )
        r = await cursor.fetchone()
        if r:
            items.append({"id": node_id, "name": f"{r[1]}.{r[0]}", "depth": depth, "item_type": "column"})

    return {"target": target_name, "upstream": items}
