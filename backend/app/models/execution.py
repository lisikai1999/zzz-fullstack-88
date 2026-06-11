from pydantic import BaseModel


class RunOut(BaseModel):
    id: int
    pipeline_id: int
    status: str
    triggered_by: str
    started_at: str | None
    finished_at: str | None
    created_at: str


class NodeExecutionOut(BaseModel):
    id: int
    node_id: int
    node_key: str | None = None
    label: str | None = None
    status: str
    started_at: str | None
    finished_at: str | None
    error_message: str | None


class RunDetail(RunOut):
    node_executions: list[NodeExecutionOut]


class ImpactRequest(BaseModel):
    table_id: int | None = None
    column_id: int | None = None
    max_depth: int = 10


class ImpactItem(BaseModel):
    id: int
    name: str
    depth: int
    item_type: str = "table"


class ImpactResponse(BaseModel):
    source: str
    affected: list[ImpactItem]
    affected_pipelines: list[dict] = []


class RootCauseResponse(BaseModel):
    target: str
    upstream: list[ImpactItem]
