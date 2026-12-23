import { usePolled } from "./api";
import { DecisionPanel } from "./DecisionPanel";
import { date, money, words } from "./format";
import { Notice, StatusBadge } from "./parts";
import { SectionsRead, Steps } from "./Steps";
import type { Claim, History, Policy, Step } from "./types";

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const path = `/claims/${claimId}`;
  const { data, error, setData } = usePolled(path);
  const claim = data as Claim | null;
  const policy = usePolled(`${path}/policy`).data as Policy | null;
  const history = usePolled(`${path}/history`).data as History | null;
  const steps = usePolled(`${path}/steps`).data as Step[] | null;

  return (
    <main>
      <a href="#/">Back to the queue</a>
      <Notice error={error} loading={!claim} />
      {claim && (
        <>
          <header className="claim-header">
            <h1>{claim.summary}</h1>
            <p>
              <span className="mono">{claim.claim_id}</span>{" "}
              <StatusBadge status={claim.status} />
              {claim.attempts > 0 && (
                <span className="attempts">
                  {" "}
                  Failed attempts: {claim.attempts}
                </span>
              )}
            </p>
          </header>
          <div className="columns">
            <div>
              <ClaimDetails claim={claim} />
              {policy && <PolicyPanel policy={policy} />}
              {history && <HistoryPanel history={history} />}
            </div>
            <div>
              <DecisionPanel claim={claim} onChange={setData} />
              <SectionsRead steps={steps ?? []} />
              <Steps steps={steps ?? []} />
            </div>
          </div>
        </>
      )}
    </main>
  );
}

function ClaimDetails({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-label="Claim">
      <h2>Claim</h2>
      <dl>
        <Fact name="Customer" value={claim.customer_name} />
        <Fact name="Type" value={words(claim.claim_type)} />
        <Fact
          name="Incident"
          value={`${date(claim.incident_date)}, ${claim.incident_location}`}
        />
        <Fact name="Submitted" value={date(claim.submitted_on)} />
      </dl>
      <h3>Story</h3>
      <p>{claim.story}</p>
      <h3>Items</h3>
      <table>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td className="number mono">{money(item.amount)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">Total claimed</th>
            <td className="number mono">{money(claim.amount_claimed)}</td>
          </tr>
        </tfoot>
      </table>
      <h3>Documents</h3>
      {claim.documents.length === 0 && <p>None attached.</p>}
      {claim.documents.map((document) => (
        <article key={document.name}>
          <h4>{document.name}</h4>
          <p>{document.content}</p>
        </article>
      ))}
    </section>
  );
}

function PolicyPanel({ policy }: Readonly<{ policy: Policy }>) {
  const { trip, plan } = policy;
  return (
    <section className="panel" aria-label="Policy">
      <h2>Policy</h2>
      <dl>
        <Fact name="Policy" value={policy.policy_id} />
        <Fact name="Bought" value={date(policy.purchased_on)} />
        <Fact name="Trip" value={trip.destination} />
        <Fact
          name="Dates"
          value={`${date(trip.departs_on)} to ${date(trip.returns_on)}`}
        />
        <Fact name="Trip cost" value={money(trip.trip_cost)} />
        <Fact name="Travelers" value={policy.travelers.join(", ")} />
        <Fact
          name="Add-ons"
          value={policy.add_ons.map((addOn) => addOn.name).join(", ") || "None"}
        />
      </dl>
      <h3>{plan.name} limits</h3>
      <dl>
        <Fact
          name="Cancellation and interruption"
          value={money(plan.trip_cancellation_max)}
        />
        <Fact
          name="Trip delay"
          value={`${money(plan.trip_delay_max)} after ${String(plan.trip_delay_waiting_hours)} hours`}
        />
        <Fact
          name="Baggage delay"
          value={`${money(plan.baggage_delay_max)} after ${String(plan.baggage_delay_waiting_hours)} hours`}
        />
        <Fact
          name="Baggage"
          value={`${money(plan.baggage_max)}, ${money(plan.per_item_limit)} per item`}
        />
        <Fact name="Passport" value={money(plan.passport_max)} />
        <Fact
          name="Emergency medical"
          value={money(plan.emergency_medical_max)}
        />
        <Fact name="Deductible" value={money(plan.deductible)} />
      </dl>
    </section>
  );
}

function HistoryPanel({ history }: Readonly<{ history: History }>) {
  return (
    <section className="panel" aria-label="Claim history">
      <h2>Claim history</h2>
      <p>Customer since {date(history.customer_since)}.</p>
      {history.previous_claims.length === 0 && <p>No earlier claims.</p>}
      <ul>
        {history.previous_claims.map((claim) => (
          <li key={claim.claim_id}>
            {date(claim.filed_on)}: {claim.summary}. {words(claim.outcome)},{" "}
            {money(claim.amount_paid)} paid.
          </li>
        ))}
      </ul>
    </section>
  );
}

function Fact({ name, value }: Readonly<{ name: string; value: string }>) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}
