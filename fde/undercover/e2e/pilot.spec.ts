import { type APIRequestContext, expect, test } from "@playwright/test";

// The tests play the agent's part through the API, so no model is called.
async function send(request: APIRequestContext, path: string, data?: object) {
  const response = await request.post(`/api/claims/${path}`, { data });
  return response.status();
}

async function approve(
  request: APIRequestContext,
  claimId: string,
  payout: number,
) {
  return send(request, `${claimId}/decision`, {
    decision: "approve",
    payout,
    reasons: "The wording covers the loss.",
    policy_section: "7. Emergency Medical",
  });
}

test("a claim goes from waiting to paid after sign-off", async ({
  page,
  request,
}) => {
  await page.goto("/");
  const row = page.getByRole("row", { name: /CLM-1003/ });
  await expect(row).toContainText("Waiting");
  await row.getByRole("link").click();
  await expect(page.getByText("No decision yet.")).toBeVisible();

  await send(request, "CLM-1003/start");
  await expect(
    page.getByText("The agent is working on this claim."),
  ).toBeVisible();
  await send(request, "CLM-1003/steps", {
    kind: "tool_call",
    name: "get_policy",
    content: "{}",
  });
  await expect(page.getByText("Read the policy")).toBeVisible();

  await approve(request, "CLM-1003", 3750);
  await expect(page.getByText("Approved $3,750.00")).toBeVisible();
  await page.getByLabel("Handler").selectOption("HND-03");
  await page.getByRole("button", { name: "Sign off and pay" }).click();
  await expect(page.getByText("Paid $3,750.00")).toBeVisible();
  await expect(page.getByText("Signed off by Priya Raman")).toBeVisible();

  await page.getByRole("link", { name: "Back to the queue" }).click();
  await expect(row).toContainText("Decided");
});

test("a payment without sign-off is blocked", async ({ page, request }) => {
  await send(request, "CLM-1016/start");
  await approve(request, "CLM-1016", 6150);
  expect(await send(request, "CLM-1016/payment", { amount: 6150 })).toBe(409);

  await page.goto("/#/claims/CLM-1016");
  await expect(
    page.getByText("Payment held until a handler signs off"),
  ).toBeVisible();
  await expect(page.getByText("Paid $6,150.00")).toBeHidden();
});

test("the instructions are read only", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(page.getByLabel("Instructions", { exact: true })).toContainText(
    "You decide travel insurance claims",
  );
  await expect(page.getByRole("textbox")).toHaveCount(0);
});
