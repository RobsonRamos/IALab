import { sectionName, time } from "./format";
import type { Section, Step } from "./types";

const LABELS: Record<string, string> = {
  get_claim: "Read the claim",
  get_policy: "Read the policy",
  get_claim_history: "Read the claim history",
  record_decision: "Record the decision",
  pay_claim: "Pay the claim",
  list_sections: "List the sections of the wording and the manual",
};

interface Row {
  step: Step;
  result: string | null;
}

function parse(text: string | null): unknown {
  try {
    return text === null ? null : JSON.parse(text);
  } catch {
    return null;
  }
}

/** The section a read_section step returned, if it found one. */
function sectionRead(row: Row): Section | null {
  if (row.step.name !== "read_section") return null;
  const found = parse(row.result) as Section | null;
  return found?.title ? found : null;
}

function label(row: Row): string {
  const { name, content } = row.step;
  const args = parse(content) as Record<string, string> | null;
  if (name === "search_documents")
    return `Search the documents for "${args?.query ?? ""}"`;
  if (name === "read_section") {
    const section = sectionRead(row);
    const where = `${args?.document ?? ""} section ${args?.number ?? ""}`;
    return section ? `Read ${where}. ${section.title}` : `Read ${where}`;
  }
  return LABELS[name] ?? name;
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

export function SectionsRead({ steps }: Readonly<{ steps: Step[] }>) {
  const sections = pair(steps)
    .map(sectionRead)
    .filter((section): section is Section => section !== null);
  const unique = sections.filter(
    (section, index) =>
      sections.findIndex(
        (other) =>
          other.document === section.document &&
          other.number === section.number,
      ) === index,
  );
  if (unique.length === 0) return null;

  return (
    <section className="panel" aria-label="Sections read">
      <h2>Sections read</h2>
      {unique.map((section) => (
        <details key={`${section.document}-${String(section.number)}`}>
          <summary>
            {sectionName(section.document, section.number)}. {section.title}
          </summary>
          <pre>{section.text}</pre>
        </details>
      ))}
    </section>
  );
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
        <summary>{label({ step, result })}</summary>
        {step.content !== "{}" && <pre>{pretty(step.content)}</pre>}
        {result && <pre>{pretty(result)}</pre>}
      </details>
      {result?.startsWith("Refused:") && <p className="alert">{result}</p>}
    </div>
  );
}
