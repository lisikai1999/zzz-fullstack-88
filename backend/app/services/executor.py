from __future__ import annotations

import asyncio
import json
from datetime import datetime

import aiosqlite

from app.database import get_db
from app.utils.graph_algorithms import topological_sort_kahn, group_by_depth


class PipelineExecutor:
    def __init__(self):
        self._active_runs: dict[int, asyncio.Task] = {}
        self._status_queues: dict[int, list[asyncio.Queue]] = {}

    async def start_run(self, pipeline_id: int, triggered_by: str = "manual") -> int:
        db = await get_db()
        try:
            cursor = await db.execute(
                "INSERT INTO pipeline_runs (pipeline_id, status, triggered_by) VALUES (?, 'pending', ?)",
                (pipeline_id, triggered_by),
            )
            run_id = cursor.lastrowid
            await db.commit()
        finally:
            await db.close()

        task = asyncio.create_task(self._execute_pipeline(run_id, pipeline_id))
        self._active_runs[run_id] = task
        return run_id

    async def cancel_run(self, run_id: int):
        task = self._active_runs.get(run_id)
        if task and not task.done():
            task.cancel()
            db = await get_db()
            try:
                await db.execute(
                    "UPDATE pipeline_runs SET status = 'cancelled', finished_at = datetime('now') WHERE id = ?",
                    (run_id,),
                )
                await db.execute(
                    "UPDATE node_executions SET status = 'cancelled' WHERE run_id = ? AND status IN ('pending', 'running')",
                    (run_id,),
                )
                await db.commit()
            finally:
                await db.close()

    async def get_run_status(self, run_id: int) -> dict:
        db = await get_db()
        try:
            cursor = await db.execute(
                "SELECT id, pipeline_id, status, triggered_by, started_at, finished_at, created_at "
                "FROM pipeline_runs WHERE id = ?", (run_id,)
            )
            run_row = await cursor.fetchone()
            if not run_row:
                return {}

            run = {
                "id": run_row[0], "pipeline_id": run_row[1], "status": run_row[2],
                "triggered_by": run_row[3], "started_at": run_row[4],
                "finished_at": run_row[5], "created_at": run_row[6],
            }

            cursor = await db.execute(
                "SELECT ne.id, ne.node_id, pn.node_key, pn.label, ne.status, ne.started_at, ne.finished_at, ne.error_message "
                "FROM node_executions ne JOIN pipeline_nodes pn ON pn.id = ne.node_id "
                "WHERE ne.run_id = ?", (run_id,)
            )
            node_execs = []
            async for r in cursor:
                node_execs.append({
                    "id": r[0], "node_id": r[1], "node_key": r[2], "label": r[3],
                    "status": r[4], "started_at": r[5], "finished_at": r[6], "error_message": r[7],
                })

            run["node_executions"] = node_execs
            return run
        finally:
            await db.close()

    def subscribe(self, run_id: int) -> asyncio.Queue:
        if run_id not in self._status_queues:
            self._status_queues[run_id] = []
        queue = asyncio.Queue()
        self._status_queues[run_id].append(queue)
        return queue

    def unsubscribe(self, run_id: int, queue: asyncio.Queue):
        if run_id in self._status_queues:
            self._status_queues[run_id] = [q for q in self._status_queues[run_id] if q is not queue]

    async def _broadcast(self, run_id: int, event: dict):
        for queue in self._status_queues.get(run_id, []):
            await queue.put(event)

    async def _execute_pipeline(self, run_id: int, pipeline_id: int):
        db = await get_db()
        try:
            await db.execute(
                "UPDATE pipeline_runs SET status = 'running', started_at = datetime('now') WHERE id = ?",
                (run_id,),
            )
            await db.commit()
            await self._broadcast(run_id, {"type": "run_status", "status": "running"})

            cursor = await db.execute("SELECT id, node_key FROM pipeline_nodes WHERE pipeline_id = ?", (pipeline_id,))
            nodes_data = [(r[0], r[1]) async for r in cursor]
            node_ids = {r[0] for r in nodes_data}
            id_to_key = {r[0]: r[1] for r in nodes_data}

            cursor = await db.execute(
                "SELECT source_node_id, target_node_id FROM pipeline_edges WHERE pipeline_id = ?", (pipeline_id,)
            )
            edges = [(r[0], r[1]) async for r in cursor]

            sorted_order, cycle = topological_sort_kahn(node_ids, edges)
            if cycle:
                await db.execute("UPDATE pipeline_runs SET status = 'failed', finished_at = datetime('now') WHERE id = ?", (run_id,))
                await db.commit()
                await self._broadcast(run_id, {"type": "run_status", "status": "failed", "error": "Cycle detected"})
                return

            for node_id in sorted_order:
                await db.execute(
                    "INSERT INTO node_executions (run_id, node_id, status) VALUES (?, ?, 'pending')",
                    (run_id, node_id),
                )
            await db.commit()

            layers = group_by_depth(sorted_order, edges)
            failed_nodes = set()

            reverse_adj = {}
            for src, tgt in edges:
                reverse_adj.setdefault(tgt, []).append(src)

            for layer in layers:
                executable = []
                for node_id in layer:
                    ancestors = reverse_adj.get(node_id, [])
                    if any(a in failed_nodes for a in ancestors):
                        await self._update_node_status(db, run_id, node_id, "skipped")
                        await self._broadcast(run_id, {"type": "node_status", "node_key": id_to_key[node_id], "status": "skipped"})
                    else:
                        executable.append(node_id)

                results = await asyncio.gather(
                    *[self._execute_node(db, run_id, node_id, id_to_key[node_id]) for node_id in executable],
                    return_exceptions=True,
                )

                for node_id, result in zip(executable, results):
                    if isinstance(result, Exception):
                        failed_nodes.add(node_id)
                        await self._update_node_status(db, run_id, node_id, "failed", error_message=str(result))
                        await self._broadcast(run_id, {"type": "node_status", "node_key": id_to_key[node_id], "status": "failed"})
                    else:
                        await self._update_node_status(db, run_id, node_id, "success")
                        await self._broadcast(run_id, {"type": "node_status", "node_key": id_to_key[node_id], "status": "success"})

            final_status = "failed" if failed_nodes else "success"
            await db.execute(
                "UPDATE pipeline_runs SET status = ?, finished_at = datetime('now') WHERE id = ?",
                (final_status, run_id),
            )
            await db.commit()
            await self._broadcast(run_id, {"type": "run_status", "status": final_status})

            # Trigger downstream pipelines on success
            if final_status == "success":
                from app.services.scheduler import scheduler
                await scheduler.trigger_downstream(pipeline_id)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            await db.execute(
                "UPDATE pipeline_runs SET status = 'failed', finished_at = datetime('now') WHERE id = ?",
                (run_id,),
            )
            await db.commit()
            await self._broadcast(run_id, {"type": "run_status", "status": "failed", "error": str(e)})
        finally:
            await db.close()
            self._active_runs.pop(run_id, None)

    async def _execute_node(self, db: aiosqlite.Connection, run_id: int, node_id: int, node_key: str):
        await self._update_node_status(db, run_id, node_id, "running")
        await self._broadcast(run_id, {"type": "node_status", "node_key": node_key, "status": "running"})

        cursor = await db.execute("SELECT config, node_type FROM pipeline_nodes WHERE id = ?", (node_id,))
        row = await cursor.fetchone()
        config = json.loads(row[0]) if row else {}
        node_type = row[1] if row else "sql_task"

        # Simulate execution with configurable delay
        delay = config.get("delay", 1)
        await asyncio.sleep(delay)

        if config.get("fail"):
            raise RuntimeError(f"Node {node_key} configured to fail")

    async def _update_node_status(self, db: aiosqlite.Connection, run_id: int, node_id: int, status: str, error_message: str | None = None):
        if status == "running":
            await db.execute(
                "UPDATE node_executions SET status = ?, started_at = datetime('now') WHERE run_id = ? AND node_id = ?",
                (status, run_id, node_id),
            )
        elif status in ("success", "failed", "skipped"):
            await db.execute(
                "UPDATE node_executions SET status = ?, finished_at = datetime('now'), error_message = ? WHERE run_id = ? AND node_id = ?",
                (status, error_message, run_id, node_id),
            )
        else:
            await db.execute(
                "UPDATE node_executions SET status = ? WHERE run_id = ? AND node_id = ?",
                (status, run_id, node_id),
            )
        await db.commit()


executor = PipelineExecutor()
