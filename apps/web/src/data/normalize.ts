import { DataType, type Field, type Table } from "apache-arrow";

import type { Row, Value } from "./types";

/**
 * Arrow cells as plain JSON-like values, so components never see BigInt, typed vectors, or
 * epoch numbers. Marts store timestamps as UTC without a zone (see transform.py), so a
 * timestamp's epoch milliseconds are read as UTC.
 */
export function cell(type: DataType, value: unknown): Value {
  if (value === null || value === undefined) return null;
  if (DataType.isTimestamp(type)) return new Date(Number(value)).toISOString();
  if (DataType.isDate(type)) return new Date(Number(value)).toISOString().slice(0, 10);
  if (typeof value === "bigint") return Number(value);
  if (DataType.isList(type)) {
    const child = type.children[0]?.type;
    const items = Array.from(value as Iterable<unknown>);
    return child ? items.map((v) => cell(child, v)) : (items as Value[]);
  }
  if (typeof value === "number" || typeof value === "string" || typeof value === "boolean") {
    return value;
  }
  return String(value);
}

export function rows(table: Table): Row[] {
  const fields: Field[] = table.schema.fields;
  const out: Row[] = [];
  for (let i = 0; i < table.numRows; i++) {
    const row: Row = {};
    for (const [j, field] of fields.entries()) {
      row[field.name] = cell(field.type, table.getChildAt(j)?.get(i));
    }
    out.push(row);
  }
  return out;
}
