from __future__ import annotations

import json
import aiosqlite

from app.utils.graph_algorithms import topological_sort_kahn


async def create_pipeline(db: aiosqlite.Connection, name: str, description: str | None = None, schedule: str | None = None) -> int:
    cursor = await db.execute(
        "INSERT INTO pipelines (name, description, schedule) VALUES (?, ?, ?)",
        (name, description, schedule),
    )
    await db.commit()
    return cursor.lastrowid


async def get_pipeline(db: aiosqlite.Connection, pipeline_id: int) -> dict | None:
    cursor = await db.execute("SELECT id, name, description, schedule, is_active, created_at, updated_at FROM pipelines WHERE id = ?", (pipeline_id,))
    row = await cursor.fetchone()
    if not row:
        return None

    pipeline = {"id": row[0], "name": row[1], "description": row[2], "schedule": row[3], "is_active": bool(row[4]), "created_at": row[5], "updated_at": row[6]}

    cursor = await db.execute(
        "SELECT id, node_key, node_type, label, config, position_x, position_y FROM pipeline_nodes WHERE pipeline_id = ?",
        (pipeline_id,)
    )
    nodes = []
    async for r in cursor:
        nodes.append({"id": r[0], "node_key": r[1], "node_type": r[2], "label": r[3], "config": json.loads(r[4]), "position_x": r[5], "position_y": r[6]})

    cursor = await db.execute(
        "SELECT pe.id, pe.source_node_id, pe.target_node_id, pe.trigger_type, "
        "sn.node_key as source_key, tn.node_key as target_key "
        "FROM pipeline_edges pe "
        "JOIN pipeline_nodes sn ON sn.id = pe.source_node_id "
        "JOIN pipeline_nodes tn ON tn.id = pe.target_node_id "
        "WHERE pe.pipeline_id = ?",
        (pipeline_id,)
    )
    edges = []
    async for r in cursor:
        edges.append({"id": r[0], "source_node_id": r[1], "target_node_id": r[2], "trigger_type": r[3], "source_key": r[4], "target_key": r[5]})

    pipeline["nodes"] = nodes
    pipeline["edges"] = edges
    return pipeline


async def list_pipelines(db: aiosqlite.Connection) -> list[dict]:
    cursor = await db.execute("SELECT id, name, description, schedule, is_active, created_at, updated_at FROM pipelines ORDER BY id")
    results = []
    async for row in cursor:
        results.append({"id": row[0], "name": row[1], "description": row[2], "schedule": row[3], "is_active": bool(row[4]), "created_at": row[5], "updated_at": row[6]})
    return results


async def update_pipeline(db: aiosqlite.Connection, pipeline_id: int, **kwargs) -> bool:
    fields = []
    values = []
    for key in ("name", "description", "schedule", "is_active"):
        if key in kwargs and kwargs[key] is not None:
            fields.append(f"{key} = ?")
            val = kwargs[key]
            if key == "is_active":
                val = 1 if val else 0
            values.append(val)

    if not fields:
        return False

    fields.append("updated_at = datetime('now')")
    values.append(pipeline_id)
    await db.execute(f"UPDATE pipelines SET {', '.join(fields)} WHERE id = ?", values)
    await db.commit()
    return True


async def delete_pipeline(db: aiosqlite.Connection, pipeline_id: int):
    await db.execute("DELETE FROM pipelines WHERE id = ?", (pipeline_id,))
    await db.commit()


async def save_layout(db: aiosqlite.Connection, pipeline_id: int, nodes: list[dict], edges: list[dict]):
    await db.execute("DELETE FROM pipeline_edges WHERE pipeline_id = ?", (pipeline_id,))
    await db.execute("DELETE FROM pipeline_nodes WHERE pipeline_id = ?", (pipeline_id,))

    node_key_to_id = {}
    for node in nodes:
        cursor = await db.execute(
            "INSERT INTO pipeline_nodes (pipeline_id, node_key, node_type, label, config, position_x, position_y) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (pipeline_id, node["node_key"], node["node_type"], node["label"],
             json.dumps(node.get("config", {})), node.get("position_x", 0), node.get("position_y", 0)),
        )
        node_key_to_id[node["node_key"]] = cursor.lastrowid

    for edge in edges:
        src_id = node_key_to_id.get(edge["source_node_key"])
        tgt_id = node_key_to_id.get(edge["target_node_key"])
        if src_id and tgt_id:
            await db.execute(
                "INSERT INTO pipeline_edges (pipeline_id, source_node_id, target_node_id, trigger_type) VALUES (?, ?, ?, ?)",
                (pipeline_id, src_id, tgt_id, edge.get("trigger_type", "on_success")),
            )

    await db.execute("UPDATE pipelines SET updated_at = datetime('now') WHERE id = ?", (pipeline_id,))
    await db.commit()


async def validate_pipeline(db: aiosqlite.Connection, pipeline_id: int) -> dict:
    cursor = await db.execute("SELECT id, node_key FROM pipeline_nodes WHERE pipeline_id = ?", (pipeline_id,))
    nodes_data = [(r[0], r[1]) async for r in cursor]

    if not nodes_data:
        return {"valid": True, "cycle_nodes": [], "errors": ["Pipeline has no nodes"]}

    node_ids = {r[0] for r in nodes_data}
    id_to_key = {r[0]: r[1] for r in nodes_data}

    cursor = await db.execute(
        "SELECT source_node_id, target_node_id FROM pipeline_edges WHERE pipeline_id = ?", (pipeline_id,)
    )
    edges = [(r[0], r[1]) async for r in cursor]

    _, cycle_node_ids = topological_sort_kahn(node_ids, edges)

    if cycle_node_ids:
        cycle_keys = [id_to_key[nid] for nid in cycle_node_ids if nid in id_to_key]
        return {"valid": False, "cycle_nodes": cycle_keys, "errors": [f"Cycle detected involving nodes: {cycle_keys}"]}

    return {"valid": True, "cycle_nodes": [], "errors": []}
