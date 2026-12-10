"""Build a bounded manual plan. The normal session validator remains authoritative."""

import re

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.qualify import qualify

from text_to_sql_api.application.reviewed_queries import ReviewedArtifact
from text_to_sql_api.domain import DataCatalog


def read_statement(sql: str) -> exp.Select:
    try:
        statements = parse(sql, read="duckdb")
    except (SqlglotError, ValueError, RecursionError):
        raise ValueError("Invalid SQL syntax. Check the SELECT and FROM clauses.") from None
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Only one read-only SELECT is supported.")
    statement = statements[0]
    ctes = list(statement.find_all(exp.CTE))
    if any(clause.args.get("recursive") for clause in statement.find_all(exp.With)):
        raise ValueError("Recursive common table expressions are unavailable.")
    if any(not isinstance(cte.this, exp.Select) for cte in ctes):
        raise ValueError("Each common table expression must contain a SELECT.")
    if (
        statement.find(exp.Into, exp.Lock, exp.Subquery)
        or len(list(statement.find_all(exp.Select))) != 1 + len(ctes)
        or any(node.comments for node in statement.walk())
    ):
        raise ValueError("Use a single SELECT without comments, nested queries or writes.")
    return statement


def manual_artifact(sql: str, catalog: DataCatalog) -> ReviewedArtifact:
    statement = read_statement(sql)
    tables = list(statement.find_all(exp.Table))
    cte_names = {cte.alias.casefold() for cte in statement.find_all(exp.CTE)}
    if cte_names:
        # Keep each query scope unambiguous for the shared field and join validator.
        catalog_names = {name.casefold() for name in catalog.relation_names}
        table_aliases = [table.alias_or_name.casefold() for table in tables]
        if catalog_names & cte_names or len(table_aliases) != len(set(table_aliases)):
            raise ValueError("Use distinct names for catalog tables, aliases and CTEs.")
        for cte in statement.find_all(exp.CTE):
            references = [t for t in tables if t.name.casefold() == cte.alias.casefold()]
            if len(references) != 1 or references[0].find_ancestor(exp.CTE) is cte:
                raise ValueError("Each common table expression must be referenced once.")
    if not tables or any(
        not isinstance(t.this, exp.Identifier)
        or t.db
        or t.catalog
        or (t.name not in catalog.relation_names and t.name.casefold() not in cte_names)
        for t in tables
    ):
        raise ValueError("Select from tables in the approved catalog only.")
    names = tuple(t.name for t in tables if t.name in catalog.relation_names)
    if len(set(names)) != len(names):
        raise ValueError("Self joins are unavailable.")
    for join in statement.find_all(exp.Join):
        on = join.args.get("on")
        if not isinstance(on, exp.EQ) or not all(
            isinstance(c, exp.Column) for c in (on.left, on.right)
        ):
            raise ValueError("Join tables on an approved pair of columns.")
    schema: dict[str, object] = {
        t.name: {f.name: f.data_type for f in t.fields} for t in catalog.relations
    }
    try:
        resolved = qualify(
            statement.copy(), dialect="duckdb", schema=schema, quote_identifiers=False
        )
    except (SqlglotError, ValueError, RecursionError):
        raise ValueError("Check column names and aliases against the schema.") from None
    aliases = {t.alias_or_name: t.name for t in resolved.find_all(exp.Table) if t.name in names}
    fields = tuple(
        sorted(
            {
                f"{aliases[c.table]}.{c.name}"
                for c in resolved.find_all(exp.Column)
                if c.table in aliases
            }
        )
    )
    links = tuple(
        r.relationship_id
        for r in catalog.relationships
        if r.left_relation in names and r.right_relation in names
    )
    return ReviewedArtifact(
        sql=sql,
        owner_id="manual",
        catalog_excerpt=", ".join(fields or names),
        relation_names=names,
        relationship_ids=links,
        selected_fields=fields,
    )


def local_edit(action: str, prompt: str, sql: str, catalog: DataCatalog) -> tuple[str, str]:
    if action == "fix":
        corrected = re.sub(r"^(SELEC|SELET|SELCT)\b", "SELECT", sql.strip(), flags=re.I)
        corrected = re.sub(r",\s+FROM\b", " FROM", corrected, flags=re.I)
        if corrected == sql.strip():
            raise ValueError("Local repair supports SELECT typos and trailing commas.")
        manual_artifact(corrected, catalog)
        return corrected, "Corrected the SELECT clause."
    statement = read_statement(sql)
    artifact = manual_artifact(sql, catalog)
    if action == "explain":
        parts = [
            f"Reads {', '.join(artifact.relation_names)}.",
            "Returns " + ", ".join(statement.named_selects) + ".",
        ]
        for clause in ("where", "group", "having", "order", "limit"):
            if statement.args.get(clause):
                parts.append(statement.args[clause].sql(dialect="duckdb"))
        return "", " ".join(parts)
    if action == "optimize":
        if statement.is_star and len(artifact.relation_names) == 1:
            table = next(t for t in catalog.relations if t.name == artifact.relation_names[0])
            statement.set("expressions", [exp.column(f.name, quoted=True) for f in table.fields])
        formatted = statement.sql(dialect="duckdb", pretty=True)
        if formatted == sql.strip():
            raise ValueError("The query already uses the local formatting rules.")
        return (
            formatted,
            "Reformatted for readability and expanded any simple wildcard.",
        )
    match = re.fullmatch(
        r"(?:limit(?: to)?|show(?: the)? first) (\d{1,4})(?: rows)?[.]?", prompt.strip(), re.I
    )
    if match and int(match[1]) > 0:
        return statement.limit(int(match[1])).sql(
            dialect="duckdb", pretty=True
        ), "Updated the row limit."
    match = re.fullmatch(r"filter (\w+) = (.{1,100})", prompt.strip(), re.I)
    if match and any(
        f.name == match[1]
        for t in catalog.relations
        if t.name in artifact.relation_names
        for f in t.fields
    ):
        condition = exp.column(match[1], quoted=True).eq(exp.Literal.string(match[2]))
        return statement.where(condition).sql(dialect="duckdb", pretty=True), "Added a filter."
    raise ValueError("Local edits support “Limit to 10 rows” or “Filter column = value”.")
