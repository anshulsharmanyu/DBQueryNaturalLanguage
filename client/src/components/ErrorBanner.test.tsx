import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ErrorBanner } from "./ErrorBanner";

describe("ErrorBanner", () => {
  it("renders the message and default title", () => {
    render(<ErrorBanner message="Something broke" />);
    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
    expect(screen.getByText("Something broke")).toBeInTheDocument();
  });

  it("renders a custom title and detail list", () => {
    render(<ErrorBanner title="Query failed" message="bad sql" details={["detail one", "detail two"]} />);
    expect(screen.getByText("Query failed")).toBeInTheDocument();
    expect(screen.getByText("detail one")).toBeInTheDocument();
    expect(screen.getByText("detail two")).toBeInTheDocument();
  });

  it("only shows action buttons that were given handlers", () => {
    render(<ErrorBanner message="m" onAskAiToFix={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Ask AI to fix" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit SQL" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Start over" })).not.toBeInTheDocument();
  });

  it("calls the right handler when a button is clicked", async () => {
    const user = userEvent.setup();
    const onEditSql = vi.fn();
    render(<ErrorBanner message="m" onEditSql={onEditSql} />);

    await user.click(screen.getByRole("button", { name: "Edit SQL" }));
    expect(onEditSql).toHaveBeenCalledTimes(1);
  });
});
