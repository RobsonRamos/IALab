import { useSyncExternalStore } from "react";
import { ClaimPage } from "./ClaimPage";
import { Instructions } from "./Instructions";
import { Queue } from "./Queue";

const CLAIM = "#/claims/";

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => {
    window.removeEventListener("hashchange", onChange);
  };
}

function Page({ route }: Readonly<{ route: string }>) {
  if (route === "#/instructions") return <Instructions />;
  if (route.startsWith(CLAIM)) {
    const claimId = route.slice(CLAIM.length);
    return <ClaimPage key={claimId} claimId={claimId} />;
  }
  return <Queue />;
}

export function App() {
  const route = useSyncExternalStore(subscribe, () => window.location.hash);
  const onInstructions = route === "#/instructions";
  return (
    <>
      <nav aria-label="Main">
        <a className="brand" href="#/">
          UnderCover
        </a>
        <a href="#/" aria-current={onInstructions ? undefined : "page"}>
          Queue
        </a>
        <a
          href="#/instructions"
          aria-current={onInstructions ? "page" : undefined}
        >
          Instructions
        </a>
      </nav>
      <Page route={route} />
    </>
  );
}
