import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SqlPreview } from "./SqlPreview";

describe("SqlPreview", () => {
  it("renders the SQL, explanation, assumptions, and warnings", () => {
    render(
      <SqlPreview
        sql="SELECT 1"
        explanation="an explanation"
        assumptions={["assumed X"]}
        warnings={["clamped Y"]}
        isRunning={false}
        onRun={vi.fn()}
      />
    );

    expect(screen.getByText("SELECT 1")).toBeInTheDocument();
    expect(screen.getByText("an explanation")).toBeInTheDocument();
    expect(screen.getByText("assumed X")).toBeInTheDocument();
    expect(screen.getByText("clamped Y")).toBeInTheDocument();
  });

  it("calls onRun with the original SQL and handEdited=false when unedited", async () => {
    const user = userEvent.setup();
    const onRun = vi.fn();
    render(<SqlPreview sql="SELECT 1" isRunning={false} onRun={onRun} />);

    await user.click(screen.getByRole("button", { name: "Run" }));

    expect(onRun).toHaveBeenCalledWith("SELECT 1", false);
  });

  it("detects hand edits and reports handEdited=true, with a visual (edited) marker", async () => {
    const user = userEvent.setup();
    const onRun = vi.fn();
    render(<SqlPreview sql="SELECT 1" isRunning={false} onRun={onRun} />);

    await user.click(screen.getByRole("button", { name: "Edit" }));
    const textarea = screen.getByRole("textbox");
    await user.clear(textarea);
    await user.type(textarea, "SELECT 2");

    expect(screen.getByText("SQL (edited)")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(onRun).toHaveBeenCalledWith("SELECT 2", true);
  });

  it("resets the draft and exits edit mode when the sql prop changes", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<SqlPreview sql="SELECT 1" isRunning={false} onRun={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "Edit" }));
    expect(screen.getByRole("textbox")).toHaveValue("SELECT 1");

    rerender(<SqlPreview sql="SELECT 2" isRunning={false} onRun={vi.fn()} />);

    expect(screen.getByText("SELECT 2")).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument(); // back to preview mode
  });

  it("disables the Run button while running and shows a running label", () => {
    render(<SqlPreview sql="SELECT 1" isRunning onRun={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Running..." })).toBeDisabled();
  });

  it("disables the Run button when the draft is emptied out", async () => {
    const user = userEvent.setup();
    render(<SqlPreview sql="SELECT 1" isRunning={false} onRun={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "Edit" }));
    await user.clear(screen.getByRole("textbox"));

    expect(screen.getByRole("button", { name: "Run" })).toBeDisabled();
  });
});
