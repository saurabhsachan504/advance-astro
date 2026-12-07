"""Read-only guard used before baseline-stamping an existing production DB."""

from __future__ import annotations

import sys

from sqlalchemy import ForeignKeyConstraint, UniqueConstraint, inspect

from .database import Base, engine
import app.models  # noqa: F401 - registers all expected tables


def schema_gaps() -> list[str]:
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    gaps: list[str] = []
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            gaps.append(f"missing table: {table.name}")
            continue
        existing_columns = {column["name"] for column in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name not in existing_columns:
                gaps.append(f"missing column: {table.name}.{column.name}")
        existing_indexes = {index["name"]: index for index in inspector.get_indexes(table.name)}
        for index in table.indexes:
            actual_index = existing_indexes.get(index.name)
            expected_columns = list(index.columns.keys())
            if actual_index is None:
                gaps.append(f"missing index: {table.name}.{index.name}")
            elif actual_index.get("column_names") != expected_columns:
                gaps.append(f"wrong index columns: {table.name}.{index.name}")
            elif bool(actual_index.get("unique")) != bool(index.unique):
                gaps.append(f"wrong index uniqueness: {table.name}.{index.name}")

        existing_unique_constraints = {
            (constraint.get("name"), tuple(constraint.get("column_names") or []))
            for constraint in inspector.get_unique_constraints(table.name)
        }
        for constraint in table.constraints:
            if isinstance(constraint, UniqueConstraint):
                expected = (constraint.name, tuple(column.name for column in constraint.columns))
                if expected not in existing_unique_constraints:
                    gaps.append(f"missing unique constraint: {table.name}.{constraint.name}")

        existing_foreign_keys = inspector.get_foreign_keys(table.name)
        for constraint in table.constraints:
            if not isinstance(constraint, ForeignKeyConstraint):
                continue
            expected_columns = [column.name for column in constraint.columns]
            expected_referred_table = constraint.elements[0].column.table.name
            expected_referred_columns = [element.column.name for element in constraint.elements]
            if not any(
                foreign_key.get("constrained_columns") == expected_columns
                and foreign_key.get("referred_table") == expected_referred_table
                and foreign_key.get("referred_columns") == expected_referred_columns
                for foreign_key in existing_foreign_keys
            ):
                gaps.append(f"missing foreign key: {table.name}.{','.join(expected_columns)}")
    return gaps


def main() -> int:
    gaps = schema_gaps()
    if gaps:
        print("Database is not safe to baseline-stamp:", file=sys.stderr)
        for gap in gaps:
            print(f"- {gap}", file=sys.stderr)
        return 1
    print("Schema check passed: all API-managed tables, columns, indexes, and constraints are present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
