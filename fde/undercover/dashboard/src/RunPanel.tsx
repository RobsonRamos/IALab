import { usePolled } from "./api";
import { runState, TODO_STATES } from "./format";
import type { Run } from "./types";

export function RunPanel() {
  const { data, loaded } = usePolled("/runs/current");
  const run = data as Run | null;
  if (!loaded) return null;

  return (
    <section className="panel run" aria-label="Current run">
      <div className="run-header">
        <h2>Current run</h2>
        {run && <p className="run-state">{runState(run)}</p>}
      </div>
      {!run && <p>The agent hasn&apos;t run yet.</p>}
      {run?.todos.length === 0 && run.status === "running" && (
        <p>Planning the run.</p>
      )}
      {run && run.todos.length > 0 && (
        <ol className="todos" aria-live="polite">
          {run.todos.map((todo, index) => {
            const [label, color] = TODO_STATES[todo.status];
            return (
              <li key={`${String(index)}-${todo.content}`}>
                <span className={`badge ${color}`}>{label}</span>
                <span>{todo.content}</span>
              </li>
            );
          })}
        </ol>
      )}
      {run?.summary && <p className="run-summary">{run.summary}</p>}
    </section>
  );
}
