import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ResultsTable } from "./ResultsTable";

describe("ResultsTable", () => {
  it("shows an empty-state message for zero rows", () => {
    render(<ResultsTable result={{ columns: [], rows: [], rowCount: 0, truncated: false, executionTimeMs: 1 }} />);
    expect(screen.getByText(/no results/i)).toBeInTheDocument();
  });

  it("renders a single-value stat callout for a 1x1 result", () => {
    render(
      <ResultsTable
        result={{
          columns: ["total_categories"],
          rows: [{ total_categories: 5 }],
          rowCount: 1,
          truncated: false,
          executionTimeMs: 1,
        }}
      />
    );
    expect(screen.getByText("total_categories")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("renders a full table for multi-row/multi-column results", () => {
    render(
      <ResultsTable
        result={{
          columns: ["category", "revenue"],
          rows: [
            { category: "Books", revenue: 100.5 },
            { category: "Electronics", revenue: 250 },
          ],
          rowCount: 2,
          truncated: false,
          executionTimeMs: 3,
        }}
      />
    );

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("Books")).toBeInTheDocument();
    expect(screen.getByText("100.50")).toBeInTheDocument();
    expect(screen.getByText("Electronics")).toBeInTheDocument();
    expect(screen.getByText("250")).toBeInTheDocument();
  });

  it("shows a truncated notice when the result was capped", () => {
    render(
      <ResultsTable
        result={{
          columns: ["id"],
          rows: [{ id: 1 }, { id: 2 }],
          rowCount: 2,
          truncated: true,
          executionTimeMs: 1,
        }}
      />
    );
    expect(screen.getByText(/truncated/i)).toBeInTheDocument();
  });

  it("renders null values as an em dash", () => {
    render(
      <ResultsTable
        result={{
          columns: ["a", "b"],
          rows: [{ a: null, b: 1 }, { a: 2, b: 2 }],
          rowCount: 2,
          truncated: false,
          executionTimeMs: 1,
        }}
      />
    );
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
