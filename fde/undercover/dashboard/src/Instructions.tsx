import { usePolled } from "./api";
import { Notice } from "./parts";
import type { Instructions as Texts } from "./types";

export function Instructions() {
  const { data, error } = usePolled("/instructions");
  const texts = data as Texts | null;

  return (
    <main>
      <h1>Agent instructions</h1>
      <p>
        What the UnderCover Agent is told. It looks up the policy wording and
        the claims manual itself. Read only.
      </p>
      <Notice error={error} loading={!texts} />
      {texts && (
        <>
          <section className="panel" aria-label="Running the queue">
            <h2>Running the queue</h2>
            <pre>{texts.queue}</pre>
          </section>
          <section className="panel" aria-label="Working a claim">
            <h2>Working a claim</h2>
            <pre>{texts.claim}</pre>
          </section>
        </>
      )}
    </main>
  );
}
