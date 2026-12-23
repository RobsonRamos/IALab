export type Status =
  | "waiting"
  | "in_progress"
  | "waiting_for_sign_off"
  | "decided"
  | "left_for_handler";

export interface Decision {
  decision: "approve" | "decline" | "refer";
  payout: number;
  reasons: string;
  policy_section: string;
  signed_off_by: string | null;
  paid_amount: number | null;
}

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  summary: string;
  submitted_on: string;
  amount_claimed: number;
  status: Status;
  attempts: number;
  decision: Decision | null;
}

export interface Claim extends ClaimSummary {
  incident_date: string;
  incident_location: string;
  story: string;
  items: { description: string; amount: number }[];
  documents: { name: string; content: string }[];
}

export interface Policy {
  policy_id: string;
  purchased_on: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
  plan: {
    name: string;
    trip_cancellation_max: number;
    trip_delay_waiting_hours: number;
    trip_delay_max: number;
    baggage_delay_waiting_hours: number;
    baggage_delay_max: number;
    baggage_max: number;
    per_item_limit: number;
    passport_max: number;
    emergency_medical_max: number;
    deductible: number;
  };
  add_ons: { name: string; effect: string }[];
}

export interface History {
  customer_since: string;
  previous_claims: {
    claim_id: string;
    filed_on: string;
    summary: string;
    outcome: string;
    amount_paid: number;
  }[];
}

export interface Step {
  step_id: number;
  kind: "message" | "tool_call" | "tool_result" | "error";
  name: string;
  content: string;
  created_at: string;
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
}

export interface Instructions {
  queue: string;
  claim: string;
}

export interface Todo {
  content: string;
  status: "pending" | "in_progress" | "done" | "left_for_handler";
}

export interface Run {
  run_id: number;
  cap: number;
  status: "running" | "finished" | "failed";
  todos: Todo[];
  summary: string | null;
  started_at: string;
  finished_at: string | null;
  claims_worked: number;
}

export interface Section {
  document: "wording" | "manual";
  number: number;
  title: string;
  text: string;
}
