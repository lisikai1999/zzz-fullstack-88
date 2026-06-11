from pydantic import BaseModel


class PipelineCreate(BaseModel):
    name: str
    description: str | None = None
    schedule: str | None = None


class PipelineUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    schedule: str | None = None
    is_active: bool | None = None


class PipelineNodeData(BaseModel):
    node_key: str
    node_type: str
    label: str
    config: dict = {}
    position_x: float = 0
    position_y: float = 0


class PipelineEdgeData(BaseModel):
    source_node_key: str
    target_node_key: str
    trigger_type: str = "on_success"


class PipelineLayout(BaseModel):
    nodes: list[PipelineNodeData]
    edges: list[PipelineEdgeData]


class PipelineOut(BaseModel):
    id: int
    name: str
    description: str | None
    schedule: str | None
    is_active: bool
    created_at: str
    updated_at: str


class PipelineDetail(PipelineOut):
    nodes: list[dict]
    edges: list[dict]


class ValidationResult(BaseModel):
    valid: bool
    cycle_nodes: list[str] = []
    errors: list[str] = []
