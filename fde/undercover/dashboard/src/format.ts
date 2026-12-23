import type { ClaimSummary, Decision, Run, Status, Todo } from "./types";

export const STATUS_LABELS: Record<Status, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  waiting_for_sign_off: "Waiting for sign-off",
  decided: "Decided",
  left_for_handler: "Left for handler",
};

/** Each to-do state, with the claim state whose color it shares. */
export const TODO_STATES: Record<Todo["status"], [string, Status]> = {
  pending: ["To do", "waiting"],
  in_progress: ["In progress", "in_progress"],
  done: ["Done", "decided"],
  left_for_handler: ["Left for handler", "left_for_handler"],
};

const RUN_LABELS: Record<Run["status"], string> = {
  running: "Running",
  finished: "Finished",
  failed: "Stopped",
};

export function runState(run: Run): string {
  return `${RUN_LABELS[run.status]}, ${String(run.claims_worked)} of ${String(run.cap)} claims`;
}

const DOCUMENT_NAMES = { wording: "Wording", manual: "Manual" };

export function sectionName(document: "wording" | "manual", number: number) {
  return `${DOCUMENT_NAMES[document]} ${String(number)}`;
}

const DECISION_LABELS: Record<Decision["decision"], string> = {
  approve: "Approved",
  decline: "Declined",
  refer: "Referred",
};

const dollars = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export function money(amount: number): string {
  return dollars.format(amount);
}

export function date(day: string): string {
  return new Date(day).toLocaleDateString("en-US", {
    dateStyle: "long",
    timeZone: "UTC",
  });
}

export function time(moment: string): string {
  return new Date(moment).toLocaleTimeString("en-US");
}

/** Turns "trip_delay" into "Trip delay". */
export function words(name: string): string {
  const text = name.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function outcome({ decision, payout }: Decision): string {
  const label = DECISION_LABELS[decision];
  return decision === "approve" ? `${label} ${money(payout)}` : label;
}

export function payment({ status, decision }: ClaimSummary): string | null {
  if (decision?.decision !== "approve") return null;
  if (status === "waiting_for_sign_off")
    return "Payment held until a handler signs off";
  if (decision.paid_amount === null) return "Not paid";
  return `Paid ${money(decision.paid_amount)}`;
}
