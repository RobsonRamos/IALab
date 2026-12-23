import { type SubmitEvent, useState } from "react";
import { post, reason, usePolled } from "./api";
import { money, outcome, payment } from "./format";
import { Notice } from "./parts";
import type { Claim, Decision, Handler, Status } from "./types";

interface Props {
  claim: Claim;
  onChange: (claim: unknown) => void;
}

const WAITING_TEXT: Partial<Record<Status, string>> = {
  in_progress: "The agent is working on this claim.",
  left_for_handler:
    "The agent failed on this claim twice, so it is left for a handler.",
};

export function DecisionPanel({ claim, onChange }: Readonly<Props>) {
  const { decision } = claim;
  return (
    <section className="panel" aria-label="Decision">
      <h2>Decision</h2>
      {decision ? (
        <>
          <p className="outcome">{outcome(decision)}</p>
          <p>{decision.reasons}</p>
          <p>Policy section: {decision.policy_section}</p>
          <p>
            <strong>{payment(claim)}</strong>
          </p>
          {decision.signed_off_by && (
            <p>Signed off by {decision.signed_off_by}</p>
          )}
          {claim.status === "waiting_for_sign_off" && (
            <SignOff
              claimId={claim.claim_id}
              decision={decision}
              onChange={onChange}
            />
          )}
        </>
      ) : (
        <p>{WAITING_TEXT[claim.status] ?? "No decision yet."}</p>
      )}
    </section>
  );
}

interface SignOffProps {
  claimId: string;
  decision: Decision;
  onChange: Props["onChange"];
}

function SignOff({ claimId, decision, onChange }: Readonly<SignOffProps>) {
  const handlers = usePolled("/handlers").data as Handler[] | null;
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      onChange(
        await post(`/claims/${claimId}/sign-off`, { handler_id: handlerId }),
      );
    } catch (cause) {
      setError(reason(cause));
      setSaving(false);
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)}>
      <label>
        Handler
        <select
          required
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          <option value="">Choose your name</option>
          {handlers?.map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}, {handler.role}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" disabled={saving}>
        Sign off and pay {money(decision.payout)}
      </button>
      <Notice error={error} loading={false} />
    </form>
  );
}
