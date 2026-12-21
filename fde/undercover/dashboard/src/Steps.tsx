import { time } from "./format";
import type { Step } from "./types";

const LABELS: Record<string, string> = {
  get_claim: "Read the claim",
  get_policy: "Read the policy",
  get_claim_history: "Read the claim history",
  record_decision: "Record the decision",
  pay_claim: "Pay the claim",
};

interface Row {
  step: Step;
  result: string | null;
}

/** Puts each tool's result with the call that asked for it. */
function pair(steps: Step[]): Row[] {
  const rows: Row[] = [];
  for (const step of steps) {
    const call = rows.find(
      (row) =>
        step.kind === "tool_result" &&
        row.step.kind === "tool_call" &&
        row.step.name === step.name &&
        row.result === null,
    );
    if (call) call.result = step.content;
    else rows.push({ step, result: null });
  }
  return rows;
}

function pretty(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

export function Steps({ steps }: Readonly<{ steps: Step[] }>) {
  return (
    <section className="panel" aria-label="Agent steps">
      <h2>Agent steps</h2>
      {steps.length === 0 && <p>The agent hasn&apos;t started.</p>}
      <ol className="steps" aria-live="polite">
        {pair(steps).map((row) => (
          <li key={row.step.step_id}>
            <span className="mono time">{time(row.step.created_at)}</span>
            {row.step.kind === "tool_call" ? (
              <ToolStep row={row} />
            ) : (
              <TextStep step={row.step} />
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

function TextStep({ step }: Readonly<{ step: Step }>) {
  if (step.kind === "error")
    return <p className="alert">The run stopped: {step.content}</p>;
  return <p>{step.content}</p>;
}

function ToolStep({ row: { step, result } }: Readonly<{ row: Row }>) {
  return (
    <div>
      <details>
        <summary>{LABELS[step.name] ?? step.name}</summary>
        {step.content !== "{}" && <pre>{pretty(step.content)}</pre>}
        {result && <pre>{pretty(result)}</pre>}
      </details>
      {result?.startsWith("Refused:") && <p className="alert">{result}</p>}
    </div>
  );
}
