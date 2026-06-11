import aiosqlite
from app.config import DATABASE_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sql_statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raw_sql TEXT NOT NULL,
    statement_type TEXT NOT NULL,
    parsed_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS lineage_tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schema_name TEXT NOT NULL DEFAULT 'default',
    table_name TEXT NOT NULL,
    table_type TEXT NOT NULL DEFAULT 'table',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(schema_name, table_name)
);

CREATE TABLE IF NOT EXISTS lineage_columns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    table_id INTEGER NOT NULL REFERENCES lineage_tables(id) ON DELETE CASCADE,
    column_name TEXT NOT NULL,
    data_type TEXT,
    ordinal_position INTEGER,
    UNIQUE(table_id, column_name)
);

CREATE TABLE IF NOT EXISTS lineage_table_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_table_id INTEGER NOT NULL REFERENCES lineage_tables(id) ON DELETE CASCADE,
    target_table_id INTEGER NOT NULL REFERENCES lineage_tables(id) ON DELETE CASCADE,
    sql_statement_id INTEGER REFERENCES sql_statements(id),
    edge_type TEXT NOT NULL DEFAULT 'data_flow',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(source_table_id, target_table_id, sql_statement_id)
);

CREATE TABLE IF NOT EXISTS lineage_column_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_column_id INTEGER NOT NULL REFERENCES lineage_columns(id) ON DELETE CASCADE,
    target_column_id INTEGER NOT NULL REFERENCES lineage_columns(id) ON DELETE CASCADE,
    transformation TEXT,
    sql_statement_id INTEGER REFERENCES sql_statements(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(source_column_id, target_column_id, sql_statement_id)
);

CREATE TABLE IF NOT EXISTS pipelines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    schedule TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pipeline_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pipeline_id INTEGER NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
    node_key TEXT NOT NULL,
    node_type TEXT NOT NULL,
    label TEXT NOT NULL,
    config TEXT NOT NULL DEFAULT '{}',
    position_x REAL NOT NULL DEFAULT 0,
    position_y REAL NOT NULL DEFAULT 0,
    UNIQUE(pipeline_id, node_key)
);

CREATE TABLE IF NOT EXISTS pipeline_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pipeline_id INTEGER NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
    source_node_id INTEGER NOT NULL REFERENCES pipeline_nodes(id) ON DELETE CASCADE,
    target_node_id INTEGER NOT NULL REFERENCES pipeline_nodes(id) ON DELETE CASCADE,
    trigger_type TEXT NOT NULL DEFAULT 'on_success',
    UNIQUE(source_node_id, target_node_id)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pipeline_id INTEGER NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    triggered_by TEXT NOT NULL DEFAULT 'manual',
    started_at TEXT,
    finished_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS node_executions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES pipeline_runs(id) ON DELETE CASCADE,
    node_id INTEGER NOT NULL REFERENCES pipeline_nodes(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    started_at TEXT,
    finished_at TEXT,
    error_message TEXT,
    output TEXT
);

CREATE TABLE IF NOT EXISTS pipeline_triggers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    upstream_pipeline_id INTEGER NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
    downstream_pipeline_id INTEGER NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
    trigger_type TEXT NOT NULL DEFAULT 'on_complete',
    UNIQUE(upstream_pipeline_id, downstream_pipeline_id)
);

CREATE INDEX IF NOT EXISTS idx_table_edges_source ON lineage_table_edges(source_table_id);
CREATE INDEX IF NOT EXISTS idx_table_edges_target ON lineage_table_edges(target_table_id);
CREATE INDEX IF NOT EXISTS idx_column_edges_source ON lineage_column_edges(source_column_id);
CREATE INDEX IF NOT EXISTS idx_column_edges_target ON lineage_column_edges(target_column_id);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_pipeline ON pipeline_runs(pipeline_id);
CREATE INDEX IF NOT EXISTS idx_node_executions_run ON node_executions(run_id);
"""


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(DATABASE_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    db = await get_db()
    try:
        await db.executescript(SCHEMA_SQL)
        await db.commit()
    finally:
        await db.close()
