import type { ExecuteResponse } from "../types/apiTypes";

interface ResultsTableProps {
  result: ExecuteResponse;
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(2);
  return String(value);
}

export function ResultsTable({ result }: ResultsTableProps) {
  const { columns, rows, truncated, rowCount, executionTimeMs } = result;

  if (rowCount === 0) {
    return (
      <div className="panel results-empty">
        <p>Query ran successfully but returned no results.</p>
      </div>
    );
  }

  if (rowCount === 1 && columns.length === 1) {
    return (
      <div className="panel">
        <div className="stat-callout">
          <div className="stat-label">{columns[0]}</div>
          <div className="stat-value">{formatCell(rows[0][columns[0]])}</div>
        </div>
        <p className="meta">
          {rowCount} row · {executionTimeMs}ms
        </p>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="table-scroll">
        <table className="results-table">
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col}>{col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>
                {columns.map((col) => (
                  <td key={col}>{formatCell(row[col])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="meta">
        {rowCount} row{rowCount === 1 ? "" : "s"}
        {truncated ? " (truncated to row limit)" : ""} · {executionTimeMs}ms
      </p>
    </div>
  );
}
