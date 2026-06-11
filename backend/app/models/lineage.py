from pydantic import BaseModel


class TableRef(BaseModel):
    id: int | None = None
    schema_name: str = "default"
    table_name: str
    table_type: str = "table"


class ColumnRef(BaseModel):
    id: int | None = None
    table_id: int
    column_name: str
    data_type: str | None = None


class TableEdge(BaseModel):
    id: int | None = None
    source_table_id: int
    target_table_id: int
    sql_statement_id: int | None = None
    edge_type: str = "data_flow"


class ColumnEdge(BaseModel):
    id: int | None = None
    source_column_id: int
    target_column_id: int
    transformation: str | None = None
    sql_statement_id: int | None = None


class LineageGraph(BaseModel):
    tables: list[TableRef]
    columns: list[ColumnRef]
    table_edges: list[TableEdge]
    column_edges: list[ColumnEdge]


class ParseRequest(BaseModel):
    sql: str
    dialect: str | None = None


class ColumnMapping(BaseModel):
    source_table: str
    source_column: str
    target_table: str
    target_column: str
    transformation: str = "direct"


class ParsedLineage(BaseModel):
    source_tables: list[str]
    target_table: str | None = None
    column_mappings: list[ColumnMapping]
    statement_type: str


class ParseResponse(BaseModel):
    statements: list[ParsedLineage]
    tables_created: int
    edges_created: int
