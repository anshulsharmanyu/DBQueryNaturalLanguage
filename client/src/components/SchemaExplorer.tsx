import { useEffect, useState } from "react";
import type { SchemaDescription } from "../types/apiTypes";
import { getSchema } from "../api/queryApi";

export function SchemaExplorer() {
  const [open, setOpen] = useState(false);
  const [schema, setSchema] = useState<SchemaDescription | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || schema || error) return;
    getSchema()
      .then(setSchema)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load schema."));
  }, [open, schema, error]);

  return (
    <div className="panel schema-explorer">
      <button type="button" className="link-btn" onClick={() => setOpen((o) => !o)}>
        {open ? "Hide" : "Show"} database schema
      </button>
      {open && (
        <div className="schema-content">
          {error && <p className="error-text">{error}</p>}
          {!error && !schema && <p className="meta">Loading schema...</p>}
          {schema &&
            schema.tables.map((table) => (
              <div key={table.name} className="schema-table">
                <h3>{table.name}</h3>
                <ul>
                  {table.columns.map((col) => (
                    <li key={col.name}>
                      <code>{col.name}</code> <span className="meta">{col.type}</span>
                      {col.isPrimaryKey ? <span className="badge badge-small">PK</span> : null}
                    </li>
                  ))}
                </ul>
                {table.foreignKeys.length > 0 && (
                  <p className="meta">
                    FKs:{" "}
                    {table.foreignKeys
                      .map((fk) => `${fk.column} → ${fk.referencesTable}.${fk.referencesColumn}`)
                      .join(", ")}
                  </p>
                )}
              </div>
            ))}
        </div>
      )}
    </div>
  );
}
