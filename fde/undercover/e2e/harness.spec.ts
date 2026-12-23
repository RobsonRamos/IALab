import { type APIRequestContext, expect, test } from "@playwright/test";

// The tests play the agents' part through the API, so no model is called.
async function post(request: APIRequestContext, path: string, data: object) {
  const response = await request.post(`/api${path}`, { data });
  expect(response.status()).toBe(200);
  return (await response.json()) as Record<string, unknown>;
}

async function startRun(request: APIRequestContext, cap: number) {
  return (await post(request, "/runs", { cap })).run_id as number;
}

function todos(...items: [string, string][]) {
  return {
    todos: items.map(([content, status]) => ({ content, status })),
  };
}

async function refer(request: APIRequestContext, claimId: string) {
  await post(request, `/claims/${claimId}/decision`, {
    decision: "refer",
    payout: 0,
    reasons: "A person needs to look.",
    policy_section: "Manual 2",
  });
}

test("a run fills its to-do list, ticks it off and ends with a summary", async ({
  page,
  request,
}) => {
  const runId = await startRun(request, 2);
  await page.goto("/");
  const run = page.getByLabel("Current run");
  await expect(run).toContainText("Running, 0 of 2 claims");
  await expect(run).toContainText("Planning the run.");

  await post(
    request,
    `/runs/${String(runId)}/todos`,
    todos(["CLM-1001 Trip delay", "pending"], ["CLM-1002 Baggage", "pending"]),
  );
  await expect(run.getByRole("listitem")).toHaveText([
    "To doCLM-1001 Trip delay",
    "To doCLM-1002 Baggage",
  ]);

  for (const claimId of ["CLM-1001", "CLM-1002"]) {
    await post(request, `/claims/${claimId}/start`, { run_id: runId });
    await refer(request, claimId);
  }
  await post(
    request,
    `/runs/${String(runId)}/todos`,
    todos(["CLM-1001 Trip delay", "done"], ["CLM-1002 Baggage", "done"]),
  );
  await expect(run.getByRole("listitem")).toHaveText([
    "DoneCLM-1001 Trip delay",
    "DoneCLM-1002 Baggage",
  ]);

  await post(request, `/runs/${String(runId)}/finish`, {
    summary: "Both claims were referred to a handler.",
  });
  await expect(run).toContainText("Finished, 2 of 2 claims");
  await expect(run).toContainText("Both claims were referred to a handler.");
});

test("a claim that fails twice is left for a handler, with the sections read", async ({
  page,
  request,
}) => {
  const runId = await startRun(request, 3);
  const section = await request.get("/api/documents/manual/sections/9");
  for (let attempt = 0; attempt < 2; attempt++) {
    await post(request, "/claims/CLM-1005/start", { run_id: runId });
    await post(request, "/claims/CLM-1005/steps", {
      kind: "tool_call",
      name: "read_section",
      content: '{"document": "manual", "number": 9}',
    });
    await post(request, "/claims/CLM-1005/steps", {
      kind: "tool_result",
      name: "read_section",
      content: await section.text(),
    });
    await post(request, "/claims/CLM-1005/fail", {});
  }

  await page.goto("/");
  await expect(page.getByRole("row", { name: /CLM-1005/ })).toContainText(
    "Left for handler",
  );
  await page.goto("/#/claims/CLM-1005");
  await expect(
    page.getByText(
      "The agent failed on this claim twice, so it is left for a handler.",
    ),
  ).toBeVisible();
  await expect(page.getByText("Failed attempts: 2")).toBeVisible();
  const read = page.getByLabel("Sections read");
  await read.getByText("Manual 9. Repeat claims").click();
  await expect(read).toContainText("third claim within any 12 month period");
  await expect(
    page.getByText("Read manual section 9. Repeat claims"),
  ).toHaveCount(2);
});
