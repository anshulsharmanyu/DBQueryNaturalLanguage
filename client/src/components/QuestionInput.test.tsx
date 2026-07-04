import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { QuestionInput } from "./QuestionInput";

describe("QuestionInput", () => {
  it("clicking an example chip fills the textarea", async () => {
    const user = userEvent.setup();
    render(<QuestionInput disabled={false} onSubmit={vi.fn()} />);

    await user.click(screen.getByText("Who are the top 5 customers by total spend?"));

    expect(screen.getByRole("textbox")).toHaveValue("Who are the top 5 customers by total spend?");
  });

  it("submits the typed question and clears the input afterward", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<QuestionInput disabled={false} onSubmit={onSubmit} />);

    await user.type(screen.getByRole("textbox"), "how many orders?");
    await user.click(screen.getByRole("button", { name: "Generate SQL" }));

    expect(onSubmit).toHaveBeenCalledWith("how many orders?");
    expect(screen.getByRole("textbox")).toHaveValue("");
  });

  it("does not submit a blank question", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<QuestionInput disabled={false} onSubmit={onSubmit} />);

    expect(screen.getByRole("button", { name: "Generate SQL" })).toBeDisabled();
    await user.type(screen.getByRole("textbox"), "   ");
    expect(screen.getByRole("button", { name: "Generate SQL" })).toBeDisabled();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("disables input and shows a busy label while disabled", () => {
    render(<QuestionInput disabled onSubmit={vi.fn()} />);

    expect(screen.getByRole("textbox")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Generating..." })).toBeDisabled();
  });
});
