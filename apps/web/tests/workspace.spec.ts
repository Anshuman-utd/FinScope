import { test, expect } from "@playwright/test";
// UI contract smoke tests deliberately intercept the BFF boundary. Backend tests cover actual
// authentication, ownership, and SEC parsing; manual live verification is recorded in docs/verification.md.
const company = {
  id: "fixture-company",
  ticker: "FIX",
  cik: "0000000001",
  name: "Fixture Issuer (test only)",
  exchange: "Test exchange",
  country: null,
  industry: null,
  provider: "sec",
};
const reported = (metric: string, value: string) => ({
  metric,
  value,
  unit: "USD",
  period_start: "2022-10-01",
  period_end: "2023-09-30",
  provenance: {
    provider: "sec",
    cik: "0000000001",
    derived: false,
    concept: "Revenues",
    taxonomy: "us-gaap",
    form: "10-K",
    accession: "0000000001-23-000001",
    filed: "2023-11-01",
    url: "https://www.sec.gov/Archives/edgar/data/1/000000000123000001/0000000001-23-000001-index.html",
  },
});
test("landing page describes implemented research and its worker requirement", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator(".landing-cta")).toContainText(
    "LangGraph-powered AI research and SEC filing RAG",
  );
  await expect(page.locator(".landing-cta")).toContainText(
    "New research is available when the worker is online",
  );
  await expect(page.locator(".landing-cta")).not.toContainText(
    "planned for a future release",
  );
});
test("signup form validates input and password visibility", async ({
  page,
}) => {
  await page.goto("/signup");
  await page.getByRole("button", { name: "Create your account" }).click();
  await expect(page.getByText("Enter a valid email address")).toBeVisible();
  await page.getByLabel("Password", { exact: true }).fill("a test password");
  await page.getByRole("button", { name: "Show password" }).click();
  await expect(page.getByLabel("Password", { exact: true })).toHaveAttribute(
    "type",
    "text",
  );
});
test("protected pages redirect to sign in", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});
test("login form shows a backend error", async ({ page }) => {
  await page.route("**/api/v1/auth/login", (route) =>
    route.fulfill({
      status: 401,
      json: { detail: "Invalid email or password" },
    }),
  );
  await page.goto("/login");
  await page.getByLabel("Email address").fill("test@example.com");
  await page.getByLabel("Password", { exact: true }).fill("wrong-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Invalid email or password" }),
  ).toHaveText("Invalid email or password");
});
// This flow uses a real local API session. Run against a disposable E2E database only.
test("authenticated search, charts, provenance, watchlist and responsive navigation", async ({
  page,
  request,
  isMobile,
}) => {
  test.skip(
    !process.env.E2E_API_URL,
    "Set E2E_API_URL to an API using a disposable test database",
  );
  const auth = await request.post(
    `${process.env.E2E_API_URL}/api/v1/auth/register`,
    {
      headers: { Origin: "http://localhost:3000", "X-FinScope-Request": "1" },
      data: {
        name: "Smoke Test",
        email: `smoke-${Date.now()}-${isMobile}@example.com`,
        password: "a secure smoke test password",
      },
    },
  );
  expect(auth.status()).toBe(201);
  const cookie = auth
    .headers()
    ["set-cookie"].split(";")[0]
    .split("=")
    .slice(1)
    .join("=");
  await page
    .context()
    .addCookies([
      { name: "finscope_session", value: cookie, url: "http://localhost:3000" },
    ]);
  let saved = false;
  await page.route("**/api/v1/watchlist**", (route) => {
    const method = route.request().method();
    if (method === "PUT") saved = true;
    if (method === "DELETE") saved = false;
    return route.fulfill({
      json: method === "GET" ? (saved ? [company] : []) : { message: "Saved" },
    });
  });
  await page.route("**/api/v1/companies/search?**", (route) =>
    route.fulfill({
      json: {
        items:
          new URL(route.request().url()).searchParams.get("q") === "NONE"
            ? []
            : [company],
        total:
          new URL(route.request().url()).searchParams.get("q") === "NONE"
            ? 0
            : 1,
        offset: 0,
        limit: 20,
        directory_updated_at: "2023-11-01",
        stale: false,
      },
    }),
  );
  await page.route("**/api/v1/companies/FIX", (route) =>
    route.fulfill({ json: company }),
  );
  await page.route("**/api/v1/companies/FIX/financials", (route) =>
    route.fulfill({
      json: {
        company,
        periods: [
          {
            fiscal_year: 2023,
            period_start: "2022-10-01",
            period_end: "2023-09-30",
            values: {
              revenue: reported("revenue", "1200000000"),
              net_income: reported("net_income", "200000000"),
            },
          },
        ],
        fetched_at: "2023-11-01",
        stale: false,
        warning: null,
      },
    }),
  );
  await page.route("**/api/v1/companies/FIX/filings?**", (route) =>
    route.fulfill({
      json: {
        items: [],
        fetched_at: "2023-11-01",
        stale: false,
        warning: null,
      },
    }),
  );
  await page.goto("/dashboard");
  await expect(page.getByText("Your next insight starts here.")).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "A clearer view, Smoke." }),
  ).toBeVisible();
  await page.goto("/companies");
  await page.getByRole("textbox", { name: "Search companies" }).fill("NONE");
  await expect(
    page.getByRole("heading", { name: "No matching companies" }),
  ).toBeVisible();
  await page.getByRole("textbox", { name: "Search companies" }).fill("FIX");
  await page.getByRole("link", { name: /Fixture Issuer/ }).click();
  await expect(page.getByRole("heading", { name: company.name })).toBeVisible();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "No reliable chart data" }),
  ).toBeVisible();
  await page.getByRole("button", { name: /^Revenue \$/ }).click();
  await expect(
    page.getByRole("heading", { name: "Behind the number" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close source details" }).click();
  await page
    .getByRole("button", { name: "Add to watchlist", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Remove from watchlist", exact: true }),
  ).toBeVisible();
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Watchlist", exact: true }).click();
  await expect(
    page.getByRole("link", { name: /Fixture Issuer/ }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Remove from watchlist" }).click();
  await expect(
    page.getByText("Make room for your next discovery."),
  ).toBeVisible();
});
