from __future__ import annotations

import asyncio
from datetime import datetime

from app.database import get_db
from app.services.executor import executor


class Scheduler:
    def __init__(self):
        self._task: asyncio.Task | None = None
        self._running = False

    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._loop())

    def stop(self):
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()

    async def _loop(self):
        while self._running:
            try:
                await self._check_schedules()
            except Exception:
                pass
            await asyncio.sleep(30)

    async def _check_schedules(self):
        db = await get_db()
        try:
            cursor = await db.execute(
                "SELECT id, schedule FROM pipelines WHERE is_active = 1 AND schedule IS NOT NULL AND schedule != ''"
            )
            pipelines = [(r[0], r[1]) async for r in cursor]
        finally:
            await db.close()

        now = datetime.now()
        for pipeline_id, schedule in pipelines:
            if _cron_matches(schedule, now):
                already_running = await self._is_running(pipeline_id)
                if not already_running:
                    await executor.start_run(pipeline_id, triggered_by="schedule")

    async def _is_running(self, pipeline_id: int) -> bool:
        db = await get_db()
        try:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM pipeline_runs WHERE pipeline_id = ? AND status = 'running'",
                (pipeline_id,),
            )
            row = await cursor.fetchone()
            return row[0] > 0
        finally:
            await db.close()

    async def trigger_downstream(self, completed_pipeline_id: int):
        """Called when a pipeline completes to trigger any downstream pipelines that depend on it."""
        db = await get_db()
        try:
            # Find pipelines that have an upstream_trigger config referencing this pipeline
            cursor = await db.execute(
                "SELECT DISTINCT p.id FROM pipelines p "
                "JOIN pipeline_nodes pn ON pn.pipeline_id = p.id "
                "WHERE p.is_active = 1 AND pn.config LIKE ?",
                (f'%"upstream_pipeline_id": {completed_pipeline_id}%',),
            )
            downstream = [r[0] async for r in cursor]

            # Also check a dedicated upstream_triggers table
            cursor = await db.execute(
                "SELECT downstream_pipeline_id FROM pipeline_triggers "
                "WHERE upstream_pipeline_id = ? AND trigger_type = 'on_complete'",
                (completed_pipeline_id,),
            )
            downstream.extend([r[0] async for r in cursor])
        except Exception:
            downstream = []
        finally:
            await db.close()

        for pid in set(downstream):
            await executor.start_run(pid, triggered_by="upstream")


def _cron_matches(cron_expr: str, dt: datetime) -> bool:
    """Simple cron parser: minute hour day_of_month month day_of_week"""
    parts = cron_expr.strip().split()
    if len(parts) != 5:
        return False

    checks = [
        (parts[0], dt.minute, 0, 59),
        (parts[1], dt.hour, 0, 23),
        (parts[2], dt.day, 1, 31),
        (parts[3], dt.month, 1, 12),
        (parts[4], dt.weekday(), 0, 6),  # 0=Monday
    ]

    for field, current, min_val, max_val in checks:
        if not _field_matches(field, current, min_val, max_val):
            return False
    return True


def _field_matches(field: str, current: int, min_val: int, max_val: int) -> bool:
    if field == '*':
        return True

    for part in field.split(','):
        if '/' in part:
            base, step = part.split('/', 1)
            step = int(step)
            if base == '*':
                if current % step == 0:
                    return True
            else:
                start = int(base)
                if (current - start) >= 0 and (current - start) % step == 0:
                    return True
        elif '-' in part:
            start, end = part.split('-', 1)
            if int(start) <= current <= int(end):
                return True
        else:
            if int(part) == current:
                return True

    return False


scheduler = Scheduler()
