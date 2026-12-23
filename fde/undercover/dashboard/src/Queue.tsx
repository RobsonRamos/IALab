import { usePolled } from "./api";
import { money, outcome, STATUS_LABELS, words } from "./format";
import { Notice, StatusBadge } from "./parts";
import { RunPanel } from "./RunPanel";
import type { ClaimSummary, Status } from "./types";

export function Queue() {
  const { data, error } = usePolled("/claims");
  const claims = data as ClaimSummary[] | null;

  return (
    <main>
      <h1>Claims queue</h1>
      <Notice error={error} loading={!claims} />
      <RunPanel />
      {claims && (
        <>
          <Counts claims={claims} />
          <div className="panel">
            <table className="queue">
              <thead>
                <tr>
                  <th>Claim</th>
                  <th>Customer</th>
                  <th>Type</th>
                  <th>Summary</th>
                  <th className="number">Claimed</th>
                  <th>Status</th>
                  <th>Decision</th>
                </tr>
              </thead>
              <tbody>
                {claims.map((claim) => (
                  <Row key={claim.claim_id} claim={claim} />
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </main>
  );
}

function Counts({ claims }: Readonly<{ claims: ClaimSummary[] }>) {
  return (
    <ul className="counts" aria-label="Claims by status">
      {(Object.keys(STATUS_LABELS) as Status[]).map((status) => (
        <li key={status} className={`count ${status}`}>
          <strong>
            {claims.filter((claim) => claim.status === status).length}
          </strong>{" "}
          {STATUS_LABELS[status]}
        </li>
      ))}
    </ul>
  );
}

function Row({ claim }: Readonly<{ claim: ClaimSummary }>) {
  return (
    <tr>
      <td>
        <a className="mono" href={`#/claims/${claim.claim_id}`}>
          {claim.claim_id}
        </a>
      </td>
      <td>{claim.customer_name}</td>
      <td>{words(claim.claim_type)}</td>
      <td className="summary">{claim.summary}</td>
      <td className="number mono">{money(claim.amount_claimed)}</td>
      <td>
        <StatusBadge status={claim.status} />
      </td>
      <td>{claim.decision && outcome(claim.decision)}</td>
    </tr>
  );
}
