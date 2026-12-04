import {
  test,
  expect,
  type Page,
  type APIRequestContext,
} from "@playwright/test";
const sessionId = "00000000-0000-4000-8000-000000000001",
  jobId = "00000000-0000-4000-8000-000000000002";
const session = {
  id: sessionId,
  title: "Synthetic financial research",
  question: "Analyze synthetic issuer financials",
  tickers: ["TEST"],
  created_at: "2026-11-26T10:00:00",
  updated_at: "2026-11-26T10:00:00",
  latest_status: "completed",
};
const job = {
  id: jobId,
  session_id: sessionId,
  question: session.question,
  status: "running",
  stage: "gather",
  attempts: 1,
  error: null,
  created_at: session.created_at,
  completed_at: null,
};
const value = {
  metric: "revenue",
  value: "1000000",
  unit: "USD",
  period_start: "2025-01-01",
  period_end: "2025-12-31",
  provenance: {
    provider: "sec",
    cik: "0000000001",
    derived: false,
    concept: "Revenues",
    form: "10-K",
    accession: "0000000001-26-000001",
  },
};
const financials = {
  company: {
    id: "company",
    ticker: "TEST",
    name: "Synthetic issuer (test fixture)",
    cik: "0000000001",
    exchange: "Test",
    country: null,
    industry: null,
    provider: "sec",
  },
  periods: [
    {
      fiscal_year: 2025,
      period_start: value.period_start,
      period_end: value.period_end,
      values: { revenue: value },
    },
  ],
  fetched_at: session.created_at,
  stale: false,
  warning: null,
};
const report = {
  id: "report-fixture",
  session_id: sessionId,
  job_id: jobId,
  title: "Synthetic research report",
  created_at: session.created_at,
  content: {
    title: "Synthetic research report",
    question: session.question,
    companies: ["TEST"],
    findings: [
      {
        text: "Reported revenue is available for inspection.",
        evidence_ids: ["F-test"],
        kind: "interpretation",
      },
    ],
    limitations: ["Synthetic browser fixture; no live data"],
    financials: [financials],
    comparison: [],
    evidence: [
      {
        id: "F-test",
        kind: "financial",
        ticker: "TEST",
        text: "Synthetic revenue evidence",
        value,
      },
    ],
    usage: { calls: 4, tokens: 1000 },
    model: "test-model",
    verification: { accepted: 1, withheld: 0 },
  },
};
async function authenticate(page: Page, request: APIRequestContext) {
  test.skip(
    !process.env.E2E_API_URL,
    "Requires a disposable local API database",
  );
  const response = await request.post(
    `${process.env.E2E_API_URL}/api/v1/auth/register`,
    {
      headers: { Origin: "http://localhost:3000", "X-FinScope-Request": "1" },
      data: {
        name: "Research QA",
        email: `research-${Date.now()}-${Math.random().toString(36).slice(2)}@example.com`,
        password: "a secure research test password",
      },
    },
  );
  expect(response.status()).toBe(201);
  const token = response
    .headers()
    ["set-cookie"].split(";")[0]
    .split("=")
    .slice(1)
    .join("=");
  await page
    .context()
    .addCookies([
      { name: "finscope_session", value: token, url: "http://localhost:3000" },
    ]);
  await page.route("**/api/v1/research/availability", (route) =>
    route.fulfill({ json: { status: "available", retry_after_seconds: 15 } }),
  );
}
test("research pages require authentication", async ({ page }) => {
  for (const path of [
    "/research",
    "/research/history",
    "/reports",
    "/compare",
  ]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/login$/);
  }
});
test("research submission streams events, opens evidence, exports, and preserves history", async ({
  page,
  request,
}) => {
  await authenticate(page, request);
  let finished = false;
  await page.route("**/api/v1/research/sessions", (route) =>
    route.fulfill({ status: 201, json: { session, job } }),
  );
  await page.route(`**/api/v1/research/sessions/${sessionId}`, (route) =>
    route.fulfill({
      json: {
        session,
        jobs: [{ ...job, status: finished ? "completed" : "running" }],
        reports: finished ? [report] : [],
      },
    }),
  );
  await page.route(`**/api/v1/research/jobs/${jobId}/events`, (route) => {
    finished = true;
    return route.fulfill({
      contentType: "text/event-stream",
      body:
        "id: 1\nevent: progress\ndata: " +
        JSON.stringify({
          id: 1,
          stage: "completed",
          kind: "completed",
          message: "Verified report saved",
          details: { tokens: 1000 },
          created_at: session.created_at,
        }) +
        "\n\n",
    });
  });
  await page.goto("/research");
  await page
    .getByRole("textbox", { name: "Research question", exact: true })
    .fill("Analyze synthetic issuer financials");
  await page
    .getByRole("button", { name: "Start research", exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(sessionId));
  await expect(
    page.getByRole("heading", { name: "Synthetic research report" }),
  ).toBeVisible();
  await expect(page.getByText("Verified report saved")).toBeVisible();
  await page.locator(".citation-list button").click();
  await expect(page.getByText("Synthetic revenue evidence")).toBeVisible();
  await page.getByRole("button", { name: "Close evidence" }).click();
  await page.route(
    "**/api/v1/research/reports/report-fixture/export?format=markdown",
    (route) =>
      route.fulfill({
        contentType: "text/markdown",
        headers: { "Content-Disposition": 'attachment; filename="report.md"' },
        body: "# Synthetic research report",
      }),
  );
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Markdown", exact: true }).click();
  expect((await download).suggestedFilename()).toBe("report.md");
  await page.route("**/api/v1/research/sessions?q=**", (route) =>
    route.fulfill({ json: [session] }),
  );
  await page.goto("/research/history");
  await expect(
    page.getByRole("heading", { name: session.title }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: session.title }),
  ).toBeVisible();
});
test("failed research offers a real retry through follow-up", async ({
  page,
  request,
}) => {
  await authenticate(page, request);
  await page.route(`**/api/v1/research/sessions/${sessionId}`, (route) =>
    route.fulfill({
      json: {
        session,
        jobs: [
          { ...job, status: "failed", error: "SEC temporarily unavailable" },
        ],
        reports: [],
      },
    }),
  );
  await page.route(`**/api/v1/research/jobs/${jobId}/events`, (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body:
        "id: 1\nevent: progress\ndata: " +
        JSON.stringify({
          id: 1,
          stage: "failed",
          kind: "failed",
          message: "SEC temporarily unavailable",
          details: {},
          created_at: session.created_at,
        }) +
        "\n\n",
    }),
  );
  await page.goto(`/research/${sessionId}`);
  await expect(
    page.getByRole("alert").filter({ hasText: "SEC temporarily unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByLabel("Follow-up question", { exact: true }),
  ).toBeEnabled();
});
test("comparison selects companies and renders period-aware values", async ({
  page,
  request,
}) => {
  await authenticate(page, request);
  await page.route("**/api/v1/research/availability", (route) =>
    route.fulfill({ json: { status: "unavailable", retry_after_seconds: 15 } }),
  );
  const other = {
    ...financials.company,
    id: "company-2",
    ticker: "OTHER",
    name: "Other synthetic issuer",
  };
  await page.route("**/api/v1/companies/search?**", (route) =>
    route.fulfill({
      json: {
        items: [financials.company, other],
        total: 2,
        limit: 20,
        offset: 0,
        stale: false,
        directory_updated_at: session.created_at,
      },
    }),
  );
  await page.route("**/api/v1/research/compare", (route) =>
    route.fulfill({
      json: {
        companies: [financials, { ...financials, company: other }],
        calculations: [
          {
            ticker: "TEST",
            start: "2023-12-31",
            end: "2025-12-31",
            period_count: 3,
            revenue_change_percent: "15",
            operating_margin_stddev_points: "1.2",
          },
        ],
        alignment_note: "Fiscal year ends differ. Missing values are not zero.",
      },
    }),
  );
  await page.goto("/compare");
  await page.getByLabel("COMPANIES", { exact: false }).fill("TEST");
  await page.getByRole("button", { name: /TEST Synthetic issuer/ }).click();
  await page.getByLabel("COMPANIES", { exact: false }).fill("OTHER");
  await page.getByRole("button", { name: /OTHER Other synthetic/ }).click();
  await page
    .getByRole("button", { name: "Compare financials", exact: true })
    .click();
  await expect(
    page.getByText("Fiscal year ends differ. Missing values are not zero."),
  ).toBeVisible();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Research this comparison" }),
  ).toBeDisabled();
});

test("availability blocks offline work, recovers online, and fails closed on API outages", async ({
  page,
  request,
}) => {
  await authenticate(page, request);
  let state = "unavailable",
    submissions = 0;
  await page.route("**/api/v1/research/availability", (route) =>
    state === "error"
      ? route.fulfill({
          status: 503,
          contentType: "text/html",
          body: "<html>Cold start</html>",
        })
      : route.fulfill({ json: { status: state, retry_after_seconds: 15 } }),
  );
  await page.route("**/api/v1/research/sessions", (route) => {
    submissions++;
    return route.fulfill({ status: 503, json: { detail: "offline" } });
  });
  await page.goto("/research");
  await page
    .getByRole("textbox", { name: "Research question", exact: true })
    .fill("Analyze the latest Apple financials");
  await expect(
    page.getByRole("button", { name: "Start research", exact: true }),
  ).toBeDisabled();
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "AI Research is temporarily unavailable" }),
  ).toBeVisible();
  expect(submissions).toBe(0);
  state = "available";
  await page.getByRole("button", { name: "Check again" }).click();
  await expect(
    page.getByRole("button", { name: "Start research", exact: true }),
  ).toBeEnabled();
  state = "error";
  await page.reload();
  await expect(
    page.getByText("We couldn’t check AI Research availability.", {
      exact: false,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Start research", exact: true }),
  ).toBeDisabled();
  state = "available";
  await page.getByRole("button", { name: "Check again" }).click();
  await expect(
    page.getByRole("button", { name: "Start research", exact: true }),
  ).toBeEnabled();
});

test("saved reports remain readable while offline and follow-ups are blocked", async ({
  page,
  request,
}) => {
  await authenticate(page, request);
  await page.route("**/api/v1/research/availability", (route) =>
    route.fulfill({ json: { status: "unavailable", retry_after_seconds: 15 } }),
  );
  await page.route(`**/api/v1/research/sessions/${sessionId}`, (route) =>
    route.fulfill({
      json: {
        session,
        jobs: [{ ...job, status: "completed" }],
        reports: [report],
      },
    }),
  );
  await page.route(`**/api/v1/research/jobs/${jobId}/events`, (route) =>
    route.abort(),
  );
  await page.goto(`/research/${sessionId}`);
  await expect(
    page.getByRole("heading", { name: report.title, exact: true }),
  ).toBeVisible();
  await expect(
    page.getByLabel("Follow-up question", { exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Research follow-up", exact: true }),
  ).toBeDisabled();
});

test("polling completes a job when the SSE connection fails", async ({
  page,
  request,
}) => {
  await authenticate(page, request);
  let reads = 0;
  await page.route(`**/api/v1/research/sessions/${sessionId}`, (route) => {
    reads++;
    return route.fulfill({
      json: {
        session,
        jobs: [{ ...job, status: reads > 1 ? "completed" : "running" }],
        reports: reads > 1 ? [report] : [],
      },
    });
  });
  await page.route(`**/api/v1/research/jobs/${jobId}/events`, (route) =>
    route.abort(),
  );
  await page.goto(`/research/${sessionId}`);
  await expect(
    page.getByRole("heading", { name: report.title, exact: true }),
  ).toBeVisible({ timeout: 15000 });
  expect(reads).toBeGreaterThan(1);
});

test("availability BFF requires a real authenticated backend session", async ({
  page,
  request,
}) => {
  test.skip(
    !process.env.E2E_API_URL,
    "Requires a disposable local API database",
  );
  expect(
    (await page.request.get("/api/v1/research/availability")).status(),
  ).toBe(401);
  await authenticate(page, request);
  await page.unroute("**/api/v1/research/availability");
  const response = await page.request.get("/api/v1/research/availability");
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({
    status: "unavailable",
    retry_after_seconds: 15,
  });
});
