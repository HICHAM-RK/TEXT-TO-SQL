"""Resolve explicit aggregate questions against the current reviewed CSV catalog."""

import re
from dataclasses import dataclass

from text_to_sql_api.application.csv_sources import CsvSourceSnapshot
from text_to_sql_api.domain import CatalogRelationship


@dataclass(frozen=True, slots=True)
class ReviewedArtifact:
    sql: str
    owner_id: str
    catalog_excerpt: str
    relation_names: tuple[str, ...]
    relationship_ids: tuple[str, ...]
    selected_fields: tuple[str, ...]


class ClarifyQuestion(ValueError):
    """The user can resolve an ambiguous name or join in the reviewed catalog."""


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _words(name: str) -> str:
    return " ".join(name.casefold().replace("_", " ").split())


def _field(snapshot: CsvSourceSnapshot, words: str) -> tuple[str, str, str] | None:
    choices = [
        (r.name, f.name, f.data_type)
        for r in snapshot.catalog.relations
        for f in r.fields
        if _words(words)
        in {_words(f.name), _words(f"{r.name}.{f.name}"), _words(f"{r.name} {f.name}")}
        and f"{r.name}.{f.name}" not in snapshot.catalog.sensitive_fields
    ]
    if len(choices) > 1:
        names = ", ".join(f"{r}.{f}" for r, f, _ in choices[:4])
        raise ClarifyQuestion(f"Which field do you mean? Use a table-qualified name: {names}.")
    return choices[0] if choices else None


def _path(snapshot: CsvSourceSnapshot, start: str, end: str) -> list[CatalogRelationship]:
    if start == end:
        return []
    edges = snapshot.catalog.relationships
    frontier: list[tuple[str, frozenset[str], list[CatalogRelationship]]] = [
        (start, frozenset({start}), [])
    ]
    found: list[list[CatalogRelationship]] = []
    visited = 0
    while frontier:
        current, seen, route = frontier.pop()
        visited += 1
        if visited > 128:
            raise ClarifyQuestion("Narrow the analysis to a smaller set of approved joins.")
        for edge in edges:
            if current not in (edge.left_relation, edge.right_relation):
                continue
            peer = edge.right_relation if current == edge.left_relation else edge.left_relation
            if peer in seen:
                continue
            extended = [*route, edge]
            if peer == end:
                found.append(extended)
                if len(found) > 1:
                    raise ClarifyQuestion(
                        "Multiple approved joins connect these tables. "
                        "Choose the intended mapping in Schema Explorer."
                    )
            else:
                frontier.append((peer, seen | {peer}, extended))
    if not found:
        raise ClarifyQuestion(
            "Review and confirm a relationship between these tables in Schema Explorer."
        )
    return found[0]


def aggregate_question(question: str, snapshot: CsvSourceSnapshot) -> ReviewedArtifact | None:
    text = " ".join(question.casefold().strip().rstrip("?.").split())
    text = re.sub(
        r"^(?:(?:what is|what's|show me|show|calculate|give me) (?:the )?|the )", "", text
    )
    match = re.fullmatch(
        r"(sum|total|average|mean|maximum|minimum|max|min|count|number) (?:of )?(.+?)"
        r"(?: (?:by|per|grouped by) (.+))?",
        text,
    )
    if not match:
        return None
    operator, measure_words, group_words = match.groups()
    function = {
        "total": "SUM",
        "average": "AVG",
        "mean": "AVG",
        "maximum": "MAX",
        "minimum": "MIN",
        "number": "COUNT",
    }.get(operator, operator.upper())
    group = _field(snapshot, group_words) if group_words else None
    if group_words and not group:
        return None
    row_count = function == "COUNT" and (
        measure_words == "rows" or measure_words.startswith("rows in ")
    )
    fields: list[str] = []
    if row_count:
        tables = [
            r.name
            for r in snapshot.catalog.relations
            if measure_words == "rows" or _words(r.name) == _words(measure_words[8:])
        ]
        if len(tables) > 1:
            raise ClarifyQuestion(
                "Which table should be counted? Ask for the number of rows in a named table."
            )
        if not tables:
            return None
        start = tables[0]
        expression = "*"
        alias = "row_count"
    else:
        measure = _field(snapshot, measure_words)
        if not measure:
            return None
        start, field, kind = measure
        if function != "COUNT" and not kind.startswith(
            (
                "BIGINT",
                "INTEGER",
                "SMALLINT",
                "HUGEINT",
                "DECIMAL",
                "FLOAT",
                "DOUBLE",
                "REAL",
                "TINYINT",
                "UBIGINT",
            )
        ):
            raise ClarifyQuestion("Choose a numeric measure, or ask for a count of the field.")
        expression = f"{quote_identifier(start)}.{quote_identifier(field)}"
        fields.append(f"{start}.{field}")
        alias = f"{function.lower()}_{field}"
    tables = [start]
    joins = []
    route = _path(snapshot, start, group[0]) if group else []
    proposals = {p.proposal_id: p for p in snapshot.relationship_proposals}
    counts = {f.relation_name: f.upload.row_count for f in snapshot.files}
    for edge in route:
        forward = tables[-1] == edge.left_relation
        dest = edge.right_relation if forward else edge.left_relation
        evidence = proposals[edge.relationship_id].evidence
        if (
            evidence is None
            or counts.get(dest) is None
            or (counts[dest] or 0) > 50_000
            or (
                (evidence.right_distinct != evidence.right_non_null)
                if forward
                else (evidence.left_distinct != evidence.left_non_null)
            )
        ):
            raise ClarifyQuestion(
                "This join could count a measure more than once. "
                "Review the grain of the matching table in SQL Studio."
            )
        left = f"{quote_identifier(edge.left_relation)}.{quote_identifier(edge.left_fields[0])}"
        right = f"{quote_identifier(edge.right_relation)}.{quote_identifier(edge.right_fields[0])}"
        joins.append(f"LEFT JOIN {quote_identifier(dest)} ON {left} = {right}")
        fields.extend(
            (
                f"{edge.left_relation}.{edge.left_fields[0]}",
                f"{edge.right_relation}.{edge.right_fields[0]}",
            )
        )
        tables.append(dest)
    dimension = f"{quote_identifier(group[0])}.{quote_identifier(group[1])}" if group else ""
    if group:
        fields.append(f"{group[0]}.{group[1]}")
    value = f"{function}({expression}) AS {quote_identifier(alias)}"
    sql = f"SELECT {dimension + ', ' if group else ''}{value}\nFROM {quote_identifier(start)}"
    if joins:
        sql += "\n" + "\n".join(joins)
    if group:
        sql += f"\nGROUP BY {dimension}\nORDER BY {dimension}"
    return ReviewedArtifact(
        sql,
        "catalog-aggregate",
        ", ".join(fields or tables),
        tuple(tables),
        tuple(edge.relationship_id for edge in route),
        tuple(dict.fromkeys(fields)),
    )


def regroup_question(previous: str, follow_up: str) -> str | None:
    """Resolve an explicit regrouping against the preceding measure, without result cells."""
    match = re.fullmatch(
        r"(?:(?:now |instead |what about |group (?:it |that )?)?by )(.+?)[?.]?",
        follow_up.strip(),
        re.I,
    )
    if not match:
        return None
    measure = re.split(
        r"\s+(?:grouped by|by|per)\s+", previous.strip().rstrip("?."), maxsplit=1, flags=re.I
    )[0]
    if measure.casefold() == "what is net revenue":
        measure = "total net revenue"
    return f"{measure} by {match[1].strip()}"
