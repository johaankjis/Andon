import { readFileSync } from "node:fs";
import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { parseSseEventPayload } from "../api/client";
import { SwarmPanel } from "../components/SwarmPanel";
import {
  createInitialDashboardState,
  dashboardReducer,
} from "../state/reducer";
import { EventEnvelope } from "../types";

const events = readFileSync(
  "../fixtures/events/live-nexus-low-three-by-ten.jsonl",
  "utf8",
)
  .trim()
  .split("\n")
  .map((line) => parseSseEventPayload(line)!);

function runAfter(log: EventEnvelope[]) {
  const state = log.reduce(
    (current, event) =>
      dashboardReducer(current, { type: "EVENT_RECEIVED", event }),
    createInitialDashboardState(),
  );
  return state.runsById[log[0].run_id];
}

it("offers a scheduled child for selection only once it has a result", () => {
  const scheduled = events.filter((event) => event.seq <= 24);
  const { rerender } = render(<SwarmPanel run={runAfter(scheduled)} />);
  const row = within(screen.getByTestId("lineage-m_2_0"));
  expect(row.getByText("Scheduled")).toBeInTheDocument();
  expect(row.queryByRole("button", { name: "m_2_0" })).toBeNull();
  expect(row.getByRole("button", { name: "m_1_6" })).toBeInTheDocument();

  rerender(<SwarmPanel run={runAfter(events)} />);
  expect(
    within(screen.getByTestId("lineage-m_2_0")).getByRole("button", {
      name: "m_2_0",
    }),
  ).toBeInTheDocument();
});

it("does not call a test execution failure a validation failure", () => {
  const failure: EventEnvelope = {
    ...events[0],
    seq: 25,
    type: "mutant.rejected",
    data: {
      id: "m_2_3",
      reason: "invalid",
      stage: "execution",
      detail: "infrastructure",
    },
  };
  render(
    <SwarmPanel
      run={runAfter([...events.filter((event) => event.seq <= 24), failure])}
    />,
  );
  const summary = screen.getByTestId("rejection-breakdown");
  expect(summary).toHaveTextContent("1 failed");
  expect(summary).not.toHaveTextContent("validation");
});
