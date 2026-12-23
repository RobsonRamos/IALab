import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Claim, Decision, Run, Step } from "./types";

const claim: Claim = {
  claim_id: "CLM-1",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  summary: "Flight canceled",
  submitted_on: "2026-06-24",
  amount_claimed: 1500,
  status: "waiting",
  attempts: 0,
  decision: null,
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  story: "My flight was canceled.",
  items: [{ description: "Hotel", amount: 1500 }],
  documents: [{ name: "Receipt", content: "Paid in full" }],
};

const approval: Decision = {
  decision: "approve",
  payout: 1500,
  reasons: "The delay is covered.",
  policy_section: "3. Trip Delay",
  signed_off_by: null,
  paid_amount: null,
};

const policy = {
  policy_id: "POL-1",
  purchased_on: "2026-04-22",
  trip: {
    destination: "Rome",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  plan: {
    name: "UnderCover First",
    trip_cancellation_max: 10000,
    trip_delay_waiting_hours: 3,
    trip_delay_max: 1500,
    baggage_delay_waiting_hours: 6,
    baggage_delay_max: 500,
    baggage_max: 3000,
    per_item_limit: 500,
    passport_max: 400,
    emergency_medical_max: 250000,
    deductible: 0,
  },
  add_ons: [],
};

const history = {
  customer_since: "2023-04-11",
  previous_claims: [
    {
      claim_id: "CLM-0",
      filed_on: "2024-08-19",
      summary: "Bag arrived late",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

function step(
  step_id: number,
  kind: Step["kind"],
  name: string,
  content: string,
): Step {
  return {
    step_id,
    kind,
    name,
    content,
    created_at: "2026-06-24T10:00:00+00:00",
  };
}

let replies: Record<string, unknown>;

function show(one: Claim, steps: Step[] = []) {
  replies["/api/claims/CLM-1"] = one;
  replies["/api/claims/CLM-1/steps"] = steps;
  window.location.hash = "#/claims/CLM-1";
  render(<App />);
}

beforeEach(() => {
  window.location.hash = "";
  replies = {
    "/api/claims/CLM-1/policy": policy,
    "/api/claims/CLM-1/history": history,
    "/api/handlers": [
      { handler_id: "HND-01", name: "Dana Whitfield", role: "Handler" },
    ],
    "/api/instructions": { queue: "Plan the run.", claim: "Decide claims." },
    "/api/runs/current": null,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      const reply = replies[path];
      return Promise.resolve(
        reply instanceof Response ? reply.clone() : Response.json(reply),
      );
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("shows a claim left for a handler", async () => {
  show({ ...claim, status: "left_for_handler", attempts: 2 });
  expect(
    await screen.findByText(
      "The agent failed on this claim twice, so it is left for a handler.",
    ),
  ).toBeDefined();
  expect(screen.getAllByText("Left for handler")).toHaveLength(1);
});

it("lists the sections the agent read", async () => {
  const section = {
    document: "manual",
    number: 10,
    title: "Meals without receipts",
    text: "Pay $35 per traveler.",
  };
  show({ ...claim, status: "decided", decision: approval }, [
    step(1, "tool_call", "search_documents", '{"query":"meals"}'),
    step(2, "tool_result", "search_documents", "[]"),
    step(3, "tool_call", "read_section", '{"document":"manual","number":10}'),
    step(4, "tool_result", "read_section", JSON.stringify(section)),
  ]);
  const read = within(await screen.findByLabelText("Sections read"));
  expect(read.getByText("Manual 10. Meals without receipts")).toBeDefined();
  expect(read.getByText("Pay $35 per traveler.")).toBeDefined();
  const steps = within(screen.getByLabelText("Agent steps"));
  expect(steps.getByText('Search the documents for "meals"')).toBeDefined();
  expect(
    steps.getByText("Read manual section 10. Meals without receipts"),
  ).toBeDefined();
});

it("lists claims in each state with counts", async () => {
  replies["/api/claims"] = [
    claim,
    { ...claim, claim_id: "CLM-2", status: "in_progress" },
    {
      ...claim,
      claim_id: "CLM-3",
      status: "waiting_for_sign_off",
      decision: approval,
    },
    {
      ...claim,
      claim_id: "CLM-4",
      status: "decided",
      decision: { ...approval, decision: "refer", payout: 0 },
    },
    { ...claim, claim_id: "CLM-5", status: "left_for_handler", attempts: 2 },
  ];
  render(<App />);
  const table = within(await screen.findByRole("table"));
  for (const label of [
    "Waiting",
    "In progress",
    "Waiting for sign-off",
    "Decided",
    "Left for handler",
    "Approved $1,500.00",
    "Referred",
  ])
    expect(table.getByText(label)).toBeDefined();
  const counts = within(screen.getByLabelText("Claims by status"));
  expect(counts.getAllByText("1")).toHaveLength(5);
});

it("updates the queue without a reload", async () => {
  vi.useFakeTimers();
  replies["/api/claims"] = [claim];
  render(<App />);
  await act(() => vi.advanceTimersByTimeAsync(0));
  replies["/api/claims"] = [{ ...claim, status: "in_progress" }];
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(
    within(screen.getByRole("table")).getByText("In progress"),
  ).toBeDefined();
});

it("says when the backend is down and keeps the last queue", async () => {
  vi.useFakeTimers();
  replies["/api/claims"] = [claim];
  render(<App />);
  await act(() => vi.advanceTimersByTimeAsync(0));
  replies["/api/claims"] = new Response("", { status: 502 });
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByRole("alert").textContent).toBe(
    "The backend isn't responding.",
  );
  expect(screen.getByText("Maya Patel")).toBeDefined();
});

it("shows both sets of instructions read only", async () => {
  window.location.hash = "#/instructions";
  render(<App />);
  const queue = within(await screen.findByLabelText("Running the queue"));
  expect(queue.getByText("Plan the run.")).toBeDefined();
  const one = within(screen.getByLabelText("Working a claim"));
  expect(one.getByText("Decide claims.")).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});

const run: Run = {
  run_id: 1,
  cap: 5,
  status: "running",
  todos: [
    { content: "CLM-1 Trip delay", status: "done" },
    { content: "CLM-2 Baggage", status: "in_progress" },
    { content: "CLM-3 Passport", status: "pending" },
    { content: "CLM-4 Baggage", status: "left_for_handler" },
  ],
  summary: null,
  started_at: "2026-06-24T10:00:00+00:00",
  finished_at: null,
  claims_worked: 3,
};

it("says when there is no run yet", async () => {
  replies["/api/claims"] = [claim];
  render(<App />);
  expect(await screen.findByText("The agent hasn't run yet.")).toBeDefined();
});

it("shows the current run's to-do list in each state", async () => {
  replies["/api/claims"] = [claim];
  replies["/api/runs/current"] = run;
  render(<App />);
  const panel = within(await screen.findByLabelText("Current run"));
  expect(await panel.findByText("Running, 3 of 5 claims")).toBeDefined();
  const items = panel.getAllByRole("listitem");
  expect(items.map((item) => item.textContent)).toEqual([
    "DoneCLM-1 Trip delay",
    "In progressCLM-2 Baggage",
    "To doCLM-3 Passport",
    "Left for handlerCLM-4 Baggage",
  ]);
});

it("shows a finished run's summary and a failed run", async () => {
  vi.useFakeTimers();
  replies["/api/claims"] = [claim];
  replies["/api/runs/current"] = {
    ...run,
    status: "finished",
    claims_worked: 5,
    summary: "Five claims decided.",
  };
  render(<App />);
  await act(() => vi.advanceTimersByTimeAsync(0));
  expect(screen.getByText("Finished, 5 of 5 claims")).toBeDefined();
  expect(screen.getByText("Five claims decided.")).toBeDefined();
  replies["/api/runs/current"] = { ...run, status: "failed" };
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByText("Stopped, 3 of 5 claims")).toBeDefined();
});

it("shows a waiting claim in full", async () => {
  show(claim);
  expect(await screen.findByText("No decision yet.")).toBeDefined();
  expect(await screen.findByText("UnderCover First limits")).toBeDefined();
  expect(await screen.findByText(/Bag arrived late/)).toBeDefined();
  expect(screen.getByText("My flight was canceled.")).toBeDefined();
  expect(screen.getByText("Paid in full")).toBeDefined();
  expect(screen.getByText("The agent hasn't started.")).toBeDefined();
});

it("shows the steps of a claim in progress", async () => {
  show({ ...claim, status: "in_progress" }, [
    step(1, "tool_call", "get_policy", "{}"),
    step(2, "tool_result", "get_policy", '{"plan":"first"}'),
    step(3, "tool_call", "pay_claim", '{"amount":1500}'),
    step(4, "tool_result", "pay_claim", "Refused: not yet"),
    step(5, "message", "agent", "Nearly there."),
    step(6, "error", "run", "No connection"),
  ]);
  expect(
    await screen.findByText("The agent is working on this claim."),
  ).toBeDefined();
  const steps = within(await screen.findByLabelText("Agent steps"));
  expect(await steps.findByText("Read the policy")).toBeDefined();
  expect(steps.getAllByRole("listitem")).toHaveLength(4);
  expect(steps.getAllByText("Refused: not yet")).toHaveLength(2);
  expect(steps.getByText("Nearly there.")).toBeDefined();
  expect(steps.getByText("The run stopped: No connection")).toBeDefined();
});

async function signOff() {
  await screen.findByText(/Dana Whitfield/);
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Sign off and pay $1,500.00" }),
  );
}

it("signs off and shows the payment", async () => {
  show({ ...claim, status: "waiting_for_sign_off", decision: approval });
  expect(
    await screen.findByText("Payment held until a handler signs off"),
  ).toBeDefined();
  replies["/api/claims/CLM-1/sign-off"] = {
    ...claim,
    status: "decided",
    decision: {
      ...approval,
      signed_off_by: "Dana Whitfield",
      paid_amount: 1500,
    },
  };
  await signOff();
  expect(await screen.findByText("Paid $1,500.00")).toBeDefined();
  expect(screen.getByText("Signed off by Dana Whitfield")).toBeDefined();
  expect(screen.queryByRole("button")).toBeNull();
});

it("shows why a sign-off was refused", async () => {
  show({ ...claim, status: "waiting_for_sign_off", decision: approval });
  replies["/api/claims/CLM-1/sign-off"] = Response.json(
    { detail: "Already signed off." },
    { status: 409 },
  );
  await signOff();
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Already signed off.",
  );
});

it("shows an approval that was never paid", async () => {
  show({ ...claim, status: "decided", decision: approval });
  expect(await screen.findByText("Not paid")).toBeDefined();
});
