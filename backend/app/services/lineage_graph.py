from __future__ import annotations

import aiosqlite


async def upsert_table(db: aiosqlite.Connection, schema_name: str, table_name: str, table_type: str = "table") -> int:
    cursor = await db.execute(
        "INSERT INTO lineage_tables (schema_name, table_name, table_type) VALUES (?, ?, ?) "
        "ON CONFLICT(schema_name, table_name) DO UPDATE SET table_type=excluded.table_type RETURNING id",
        (schema_name, table_name, table_type),
    )
    row = await cursor.fetchone()
    return row[0]


async def upsert_column(db: aiosqlite.Connection, table_id: int, column_name: str, data_type: str | None = None) -> int:
    cursor = await db.execute(
        "INSERT INTO lineage_columns (table_id, column_name, data_type) VALUES (?, ?, ?) "
        "ON CONFLICT(table_id, column_name) DO UPDATE SET data_type=COALESCE(excluded.data_type, data_type) RETURNING id",
        (table_id, column_name, data_type),
    )
    row = await cursor.fetchone()
    return row[0]


async def add_table_edge(db: aiosqlite.Connection, source_id: int, target_id: int, stmt_id: int | None = None) -> int:
    cursor = await db.execute(
        "INSERT OR IGNORE INTO lineage_table_edges (source_table_id, target_table_id, sql_statement_id) VALUES (?, ?, ?)",
        (source_id, target_id, stmt_id),
    )
    return cursor.lastrowid


async def add_column_edge(
    db: aiosqlite.Connection, src_col_id: int, tgt_col_id: int, transformation: str | None = None, stmt_id: int | None = None
) -> int:
    cursor = await db.execute(
        "INSERT OR IGNORE INTO lineage_column_edges (source_column_id, target_column_id, transformation, sql_statement_id) "
        "VALUES (?, ?, ?, ?)",
        (src_col_id, tgt_col_id, transformation, stmt_id),
    )
    return cursor.lastrowid


async def save_sql_statement(db: aiosqlite.Connection, raw_sql: str, statement_type: str) -> int:
    cursor = await db.execute(
        "INSERT INTO sql_statements (raw_sql, statement_type) VALUES (?, ?)",
        (raw_sql, statement_type),
    )
    return cursor.lastrowid


async def store_parsed_lineage(db: aiosqlite.Connection, sql: str, parsed_results: list) -> dict:
    from app.services.sql_parser import ParsedLineage

    tables_created = 0
    edges_created = 0

    for result in parsed_results:
        stmt_id = await save_sql_statement(db, sql, result.statement_type)

        target_table_id = None
        if result.target_table:
            schema, tname = _split_table_name(result.target_table)
            target_table_id = await upsert_table(db, schema, tname)
            tables_created += 1

        source_table_ids = {}
        for src in result.source_tables:
            schema, tname = _split_table_name(src)
            src_id = await upsert_table(db, schema, tname)
            source_table_ids[src] = src_id
            tables_created += 1

            if target_table_id:
                await add_table_edge(db, src_id, target_table_id, stmt_id)
                edges_created += 1

        for mapping in result.column_mappings:
            src_table_name = mapping.source_table
            if src_table_name and src_table_name in source_table_ids:
                src_table_id = source_table_ids[src_table_name]
                src_col_id = await upsert_column(db, src_table_id, mapping.source_column)

                if target_table_id and mapping.target_column:
                    tgt_col_id = await upsert_column(db, target_table_id, mapping.target_column)
                    await add_column_edge(db, src_col_id, tgt_col_id, mapping.transformation, stmt_id)
                    edges_created += 1

    await db.commit()
    return {"tables_created": tables_created, "edges_created": edges_created}


async def get_full_graph(db: aiosqlite.Connection, level: str = "table") -> dict:
    tables = []
    cursor = await db.execute("SELECT id, schema_name, table_name, table_type FROM lineage_tables")
    async for row in cursor:
        tables.append({"id": row[0], "schema_name": row[1], "table_name": row[2], "table_type": row[3]})

    table_edges = []
    cursor = await db.execute(
        "SELECT id, source_table_id, target_table_id, edge_type FROM lineage_table_edges"
    )
    async for row in cursor:
        table_edges.append({"id": row[0], "source_table_id": row[1], "target_table_id": row[2], "edge_type": row[3]})

    columns = []
    column_edges = []
    if level == "column":
        cursor = await db.execute("SELECT id, table_id, column_name, data_type FROM lineage_columns")
        async for row in cursor:
            columns.append({"id": row[0], "table_id": row[1], "column_name": row[2], "data_type": row[3]})

        cursor = await db.execute(
            "SELECT id, source_column_id, target_column_id, transformation FROM lineage_column_edges"
        )
        async for row in cursor:
            column_edges.append({
                "id": row[0], "source_column_id": row[1],
                "target_column_id": row[2], "transformation": row[3]
            })

    return {
        "tables": tables,
        "table_edges": table_edges,
        "columns": columns,
        "column_edges": column_edges,
    }


async def get_table_upstream(db: aiosqlite.Connection, table_id: int, depth: int = 3) -> dict:
    visited = set()
    nodes = []
    edges = []
    queue = [(table_id, 0)]

    while queue:
        current_id, current_depth = queue.pop(0)
        if current_id in visited or current_depth > depth:
            continue
        visited.add(current_id)

        cursor = await db.execute(
            "SELECT t.id, t.schema_name, t.table_name, t.table_type "
            "FROM lineage_tables t WHERE t.id = ?", (current_id,)
        )
        row = await cursor.fetchone()
        if row:
            nodes.append({"id": row[0], "schema_name": row[1], "table_name": row[2], "table_type": row[3], "depth": current_depth})

        cursor = await db.execute(
            "SELECT e.id, e.source_table_id, e.target_table_id FROM lineage_table_edges e WHERE e.target_table_id = ?",
            (current_id,)
        )
        async for edge_row in cursor:
            edges.append({"id": edge_row[0], "source_table_id": edge_row[1], "target_table_id": edge_row[2]})
            if edge_row[1] not in visited:
                queue.append((edge_row[1], current_depth + 1))

    return {"nodes": nodes, "edges": edges}


async def get_table_downstream(db: aiosqlite.Connection, table_id: int, depth: int = 3) -> dict:
    visited = set()
    nodes = []
    edges = []
    queue = [(table_id, 0)]

    while queue:
        current_id, current_depth = queue.pop(0)
        if current_id in visited or current_depth > depth:
            continue
        visited.add(current_id)

        cursor = await db.execute(
            "SELECT t.id, t.schema_name, t.table_name, t.table_type "
            "FROM lineage_tables t WHERE t.id = ?", (current_id,)
        )
        row = await cursor.fetchone()
        if row:
            nodes.append({"id": row[0], "schema_name": row[1], "table_name": row[2], "table_type": row[3], "depth": current_depth})

        cursor = await db.execute(
            "SELECT e.id, e.source_table_id, e.target_table_id FROM lineage_table_edges e WHERE e.source_table_id = ?",
            (current_id,)
        )
        async for edge_row in cursor:
            edges.append({"id": edge_row[0], "source_table_id": edge_row[1], "target_table_id": edge_row[2]})
            if edge_row[2] not in visited:
                queue.append((edge_row[2], current_depth + 1))

    return {"nodes": nodes, "edges": edges}


def _split_table_name(full_name: str) -> tuple[str, str]:
    parts = full_name.split(".")
    if len(parts) >= 2:
        return parts[-2], parts[-1]
    return "default", parts[0]
