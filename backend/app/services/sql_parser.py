from __future__ import annotations

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import build_scope, Scope


@dataclass
class ColumnMapping:
    source_table: str
    source_column: str
    target_table: str
    target_column: str
    transformation: str = "direct"


@dataclass
class ParsedLineage:
    source_tables: list[str] = field(default_factory=list)
    target_table: str | None = None
    column_mappings: list[ColumnMapping] = field(default_factory=list)
    statement_type: str = "SELECT"


def parse_sql_lineage(sql: str, dialect: str | None = None) -> list[ParsedLineage]:
    statements = sqlglot.parse(sql, read=dialect)
    results = []
    for stmt in statements:
        if stmt is None:
            continue
        result = _extract_lineage(stmt)
        if result:
            results.append(result)
    return results


def _extract_lineage(stmt: exp.Expression) -> ParsedLineage | None:
    if isinstance(stmt, exp.Insert):
        return _extract_from_insert(stmt)
    elif isinstance(stmt, exp.Create):
        if stmt.find(exp.Select):
            return _extract_from_ctas(stmt)
        return None
    elif isinstance(stmt, exp.Select):
        return _extract_from_select(stmt, target_table=None)
    elif isinstance(stmt, exp.Union):
        return _extract_from_union(stmt, target_table=None)
    return None


def _extract_from_insert(stmt: exp.Insert) -> ParsedLineage:
    target = _get_table_name(stmt.this)
    select_part = stmt.expression

    insert_columns = []
    if stmt.args.get("columns"):
        insert_columns = [col.name for col in stmt.args["columns"]]
    elif isinstance(stmt.this, exp.Schema) and stmt.this.expressions:
        insert_columns = [col.name for col in stmt.this.expressions]

    if isinstance(select_part, exp.Union):
        lineage = _extract_from_union(select_part, target_table=target)
    elif isinstance(select_part, exp.Select):
        lineage = _extract_from_select(select_part, target_table=target)
    else:
        lineage = ParsedLineage(target_table=target, statement_type="INSERT")
        return lineage

    # Resolve CTEs that live on the INSERT node itself
    cte_names_on_insert = _collect_cte_names(stmt)
    if cte_names_on_insert:
        cte_infos = _resolve_cte_lineage(stmt)
        for cte_name, info in cte_infos.items():
            real_sources = [s for s in info.source_tables if s not in cte_names_on_insert]
            for src in real_sources:
                if src not in lineage.source_tables:
                    lineage.source_tables.append(src)
        lineage.source_tables = [s for s in lineage.source_tables if s not in cte_names_on_insert]
        lineage.column_mappings = _resolve_cte_in_mappings(
            lineage.column_mappings, cte_infos, cte_names_on_insert
        )

    lineage.target_table = target
    lineage.statement_type = "INSERT"

    if insert_columns:
        # Build a map from SELECT output position name → INSERT column name
        select_part_for_names = stmt.expression
        if isinstance(select_part_for_names, exp.Select):
            select_output_names = [_get_output_column_name(e, i) for i, e in enumerate(select_part_for_names.expressions)]
        else:
            select_output_names = []

        col_rename = {}
        for i, ins_col in enumerate(insert_columns):
            if i < len(select_output_names):
                col_rename[select_output_names[i]] = ins_col
            col_rename[f"col_{i}"] = ins_col

        for mapping in lineage.column_mappings:
            if mapping.target_column in col_rename:
                mapping.target_column = col_rename[mapping.target_column]
            mapping.target_table = target
    else:
        for mapping in lineage.column_mappings:
            mapping.target_table = target

    return lineage


def _extract_from_ctas(stmt: exp.Create) -> ParsedLineage:
    target = _get_table_name(stmt.this)
    select_part = stmt.expression

    if isinstance(select_part, exp.Union):
        lineage = _extract_from_union(select_part, target_table=target)
    elif isinstance(select_part, exp.Select):
        lineage = _extract_from_select(select_part, target_table=target)
    else:
        return ParsedLineage(target_table=target, statement_type="CREATE_TABLE_AS")

    lineage.target_table = target
    lineage.statement_type = "CREATE_TABLE_AS"
    return lineage


def _extract_from_select(stmt: exp.Select, target_table: str | None) -> ParsedLineage:
    source_tables = _collect_source_tables(stmt)
    cte_names = _collect_cte_names(stmt)
    source_tables = [t for t in source_tables if t not in cte_names]

    cte_infos = _resolve_cte_lineage(stmt)
    for cte_name, info in cte_infos.items():
        real_sources = [s for s in info.source_tables if s not in cte_names]
        source_tables.extend(real_sources)
    source_tables = sorted(set(source_tables))

    column_mappings = _extract_column_mappings(stmt, target_table, cte_names)
    column_mappings = _resolve_cte_in_mappings(column_mappings, cte_infos, cte_names)

    return ParsedLineage(
        source_tables=source_tables,
        target_table=target_table,
        column_mappings=column_mappings,
        statement_type="SELECT",
    )


def _extract_from_union(stmt: exp.Union, target_table: str | None) -> ParsedLineage:
    all_sources = set()
    all_mappings: list[ColumnMapping] = []
    all_cte_names = _collect_cte_names(stmt)

    for select in _iter_union_selects(stmt):
        sources = _collect_source_tables(select)
        sources = [t for t in sources if t not in all_cte_names]
        all_sources.update(sources)

        mappings = _extract_column_mappings(select, target_table, all_cte_names)
        all_mappings.extend(mappings)

    return ParsedLineage(
        source_tables=list(all_sources),
        target_table=target_table,
        column_mappings=all_mappings,
        statement_type="SELECT",
    )


def _iter_union_selects(union: exp.Union):
    left = union.this
    right = union.expression
    if isinstance(left, exp.Union):
        yield from _iter_union_selects(left)
    elif isinstance(left, exp.Select):
        yield left
    if isinstance(right, exp.Union):
        yield from _iter_union_selects(right)
    elif isinstance(right, exp.Select):
        yield right


@dataclass
class CteColumnInfo:
    """Tracks how a CTE output column maps back to real source table columns."""
    cte_output_col: str
    source_table: str
    source_column: str
    transformation: str


@dataclass
class CteInfo:
    """Full lineage info for a single CTE."""
    source_tables: list[str]
    column_map: list[CteColumnInfo]


def _resolve_cte_lineage(stmt: exp.Expression) -> dict[str, CteInfo]:
    cte_infos: dict[str, CteInfo] = {}
    for cte in stmt.find_all(exp.CTE):
        cte_name = cte.alias
        cte_body = cte.this
        cte_cte_names = set(cte_infos.keys())

        sources = _collect_source_tables(cte_body)
        real_sources = []
        for src in sources:
            if src in cte_infos:
                real_sources.extend(cte_infos[src].source_tables)
            else:
                real_sources.append(src)

        # Build alias → real table name map for this CTE body
        alias_map = _build_alias_map(cte_body)

        col_map: list[CteColumnInfo] = []
        if isinstance(cte_body, exp.Select):
            for idx, expr in enumerate(cte_body.expressions):
                output_name = _get_output_column_name(expr, idx)
                inner_sources = _trace_column_sources(expr, cte_body, cte_cte_names)
                transform = _detect_transformation(expr)

                for src_tbl, src_col, src_transform in inner_sources:
                    # Resolve alias to real table name
                    resolved_tbl = alias_map.get(src_tbl, src_tbl) if src_tbl else ""

                    if resolved_tbl in cte_infos:
                        # Penetrate through upstream CTE
                        upstream = cte_infos[resolved_tbl]
                        found = False
                        for ucol in upstream.column_map:
                            if ucol.cte_output_col == src_col:
                                combined_transform = src_transform if src_transform != "direct" else ucol.transformation
                                col_map.append(CteColumnInfo(
                                    cte_output_col=output_name,
                                    source_table=ucol.source_table,
                                    source_column=ucol.source_column,
                                    transformation=combined_transform,
                                ))
                                found = True
                        if not found:
                            for real_src in upstream.source_tables:
                                col_map.append(CteColumnInfo(
                                    cte_output_col=output_name,
                                    source_table=real_src,
                                    source_column=src_col,
                                    transformation=src_transform,
                                ))
                    else:
                        final_tbl = resolved_tbl if resolved_tbl else (real_sources[0] if real_sources else "")
                        col_map.append(CteColumnInfo(
                            cte_output_col=output_name,
                            source_table=final_tbl,
                            source_column=src_col,
                            transformation=transform,
                        ))

        cte_infos[cte_name] = CteInfo(source_tables=list(set(real_sources)), column_map=col_map)

    return cte_infos


def _resolve_cte_in_mappings(
    mappings: list[ColumnMapping],
    cte_infos: dict[str, CteInfo],
    cte_names: set[str],
) -> list[ColumnMapping]:
    resolved = []
    for m in mappings:
        if m.source_table in cte_names and m.source_table in cte_infos:
            info = cte_infos[m.source_table]
            # Find column-level mapping through the CTE
            matched = [c for c in info.column_map if c.cte_output_col == m.source_column]
            if matched:
                for c in matched:
                    combined_transform = m.transformation if m.transformation != "direct" else c.transformation
                    resolved.append(ColumnMapping(
                        source_table=c.source_table,
                        source_column=c.source_column,
                        target_table=m.target_table,
                        target_column=m.target_column,
                        transformation=combined_transform,
                    ))
            else:
                # Column not found in CTE map — fallback to real sources
                for src in info.source_tables:
                    resolved.append(ColumnMapping(
                        source_table=src,
                        source_column=m.source_column,
                        target_table=m.target_table,
                        target_column=m.target_column,
                        transformation=m.transformation,
                    ))
        else:
            resolved.append(m)
    return resolved


def _build_alias_map(stmt: exp.Expression) -> dict[str, str]:
    """Build mapping from table alias → real table name for FROM/JOIN clause."""
    alias_map = {}
    for table in stmt.find_all(exp.Table):
        real_name = _get_table_name(table)
        if table.alias:
            alias_map[table.alias] = real_name
        # Also map the table name to itself for consistency
        alias_map[real_name] = real_name
    return alias_map


def _collect_source_tables(stmt: exp.Expression) -> list[str]:
    tables = set()
    for table in stmt.find_all(exp.Table):
        name = _get_table_name(table)
        if name:
            tables.add(name)
    return sorted(tables)


def _collect_cte_names(stmt: exp.Expression) -> set[str]:
    cte_names = set()
    for cte in stmt.find_all(exp.CTE):
        if cte.alias:
            cte_names.add(cte.alias)
    return cte_names


def _extract_column_mappings(
    select: exp.Select, target_table: str | None, cte_names: set[str]
) -> list[ColumnMapping]:
    mappings = []
    expressions = select.expressions
    alias_map = _build_alias_map(select)

    for idx, expr in enumerate(expressions):
        target_col = _get_output_column_name(expr, idx)
        source_cols = _trace_column_sources(expr, select, cte_names)

        for src_table, src_col, transform in source_cols:
            # Resolve table alias to real name (unless it's a CTE reference)
            resolved_table = src_table
            if src_table and src_table not in cte_names:
                resolved_table = alias_map.get(src_table, src_table)
            mappings.append(
                ColumnMapping(
                    source_table=resolved_table,
                    source_column=src_col,
                    target_table=target_table or "",
                    target_column=target_col,
                    transformation=transform,
                )
            )

    return mappings


def _get_output_column_name(expr: exp.Expression, idx: int) -> str:
    if isinstance(expr, exp.Alias):
        return expr.alias
    if isinstance(expr, exp.Column):
        return expr.name
    return f"col_{idx}"


def _trace_column_sources(
    expr: exp.Expression, select: exp.Select, cte_names: set[str]
) -> list[tuple[str, str, str]]:
    sources = []
    transform = _detect_transformation(expr)

    inner = expr.this if isinstance(expr, exp.Alias) else expr

    if isinstance(inner, exp.Column):
        table_name = inner.table or ""
        if table_name in cte_names:
            sources.append((table_name, inner.name, transform))
        else:
            resolved_table = table_name or _resolve_table_from_context(inner, select)
            sources.append((resolved_table, inner.name, transform))
    elif isinstance(inner, exp.Star):
        sources.append(("*", "*", "star"))
    else:
        for col in inner.find_all(exp.Column):
            table_name = col.table or ""
            if table_name in cte_names:
                sources.append((table_name, col.name, transform))
            else:
                resolved_table = table_name or _resolve_table_from_context(col, select)
                sources.append((resolved_table, col.name, transform))

    return sources


def _resolve_table_from_context(col: exp.Column, select: exp.Select) -> str:
    from_clause = select.find(exp.From)
    if from_clause:
        table = from_clause.find(exp.Table)
        if table:
            if table.alias:
                return table.alias
            return _get_table_name(table)
    return ""


def _detect_transformation(expr: exp.Expression) -> str:
    inner = expr.this if isinstance(expr, exp.Alias) else expr

    if isinstance(inner, exp.Column):
        return "direct"

    agg_types = (exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max)
    for agg in agg_types:
        if isinstance(inner, agg) or inner.find(agg):
            return type(inner).__name__ if isinstance(inner, agg) else inner.find(agg).__class__.__name__

    func = inner.find(exp.Func)
    if func and not isinstance(inner, exp.Column):
        return func.key

    if isinstance(inner, exp.Cast):
        return "cast"

    if isinstance(inner, (exp.Add, exp.Sub, exp.Mul, exp.Div)):
        return "expression"

    return "expression"


def _get_table_name(table: exp.Expression) -> str:
    if isinstance(table, exp.Table):
        parts = []
        if table.catalog:
            parts.append(table.catalog)
        if table.db:
            parts.append(table.db)
        parts.append(table.name)
        return ".".join(parts)
    if hasattr(table, "this") and isinstance(table.this, exp.Table):
        return _get_table_name(table.this)
    if hasattr(table, "name"):
        return table.name
    return str(table)
