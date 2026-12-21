import { usePolled } from "./api";
import { Notice } from "./parts";
import type { Text } from "./types";

export function Instructions() {
  const instructions = usePolled("/instructions");
  const wording = usePolled("/policy-wording");
  const text = instructions.data as Text | null;
  const policy = wording.data as Text | null;

  return (
    <main>
      <h1>Agent instructions</h1>
      <p>
        What the UnderCover Agent is told before it works a claim. Read only.
      </p>
      <Notice error={instructions.error ?? wording.error} loading={!text} />
      {text && (
        <section className="panel" aria-label="Instructions">
          <pre>{text.text}</pre>
        </section>
      )}
      {policy && (
        <details className="panel">
          <summary>Policy wording, sent with the instructions</summary>
          <pre>{policy.text}</pre>
        </details>
      )}
    </main>
  );
}
