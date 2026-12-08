import { expect, test, type Page, type Route } from "@playwright/test";

const account = {
  id: "e2e-user",
  email: "e2e@example.test",
  name: "E2E User",
  provider: "google",
  is_admin: false,
};

const profile = {
  id: "e2e-profile",
  name: "E2E Profile",
  relationship: "Self",
  birth_datetime: "1995-08-15T10:30",
  place: "New Delhi, India",
  timezone: "Asia/Kolkata",
  latitude: 28.6139,
  longitude: 77.209,
  marital_status: "unknown",
  children_status: "unknown",
  updated_at: "2026-12-07T10:30:00Z",
};

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

async function mockWorkspaceApi(page: Page, signedIn: boolean) {
  const profiles: typeof profile[] = [];
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;

    if (path === "/api/v1/auth/config") return json(route, { google_enabled: true });
    if (path === "/api/v1/auth/me") return json(route, { authenticated: signedIn, user: signedIn ? account : null });
    if (path === "/api/v1/profiles" && request.method() === "GET") return json(route, { profiles });
    if (path === "/api/v1/profiles" && request.method() === "POST") {
      const saved = { ...profile, ...request.postDataJSON(), id: `e2e-profile-${profiles.length + 1}` };
      profiles.push(saved);
      return json(route, { profile: saved }, 201);
    }
    if (path === "/api/v1/account/export") {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ export_version: "e2e" }) });
    }
    if (path === "/api/v1/account" && request.method() === "DELETE") return json(route, { deleted: true });
    return json(route, { detail: `Unexpected E2E request: ${request.method()} ${path}` }, 500);
  });
}

test("guest workspace keeps profile creation behind Google sign-in", async ({ page }) => {
  await mockWorkspaceApi(page, false);
  await page.goto("/workspace");

  await expect(page.locator(".workspace-account .google-login")).toBeVisible();
  await expect(page.getByText("Sign in with Google before adding a private birth profile.")).toBeVisible();
});

test("signed-in user can save a profile and reaches privacy controls", async ({ page }) => {
  await mockWorkspaceApi(page, true);
  await page.goto("/workspace");

  const [brand, location, language] = await Promise.all([
    page.locator(".workspace-brand").boundingBox(),
    page.locator(".location-search-trigger").boundingBox(),
    page.locator(".language-toggle").boundingBox(),
  ]);
  expect(brand).not.toBeNull();
  expect(location).not.toBeNull();
  expect(language).not.toBeNull();
  expect(brand!.x + brand!.width + 8).toBeLessThan(location!.x);
  expect(location!.x + location!.width + 8).toBeLessThan(language!.x);
  expect(Math.max(brand!.y, location!.y)).toBeLessThan(Math.min(brand!.y + brand!.height, location!.y + location!.height));

  await page.getByRole("button", { name: "Add your first profile" }).click();
  await expect(page.getByRole("dialog", { name: "Add profile" })).toBeVisible();
  await page.getByLabel("Name").fill("E2E Profile");
  await page.getByLabel("Birth place / location").fill("New Delhi, India");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("E2E Profile", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Privacy" }).click();
  await expect(page.getByRole("dialog", { name: "Your data, your control." })).toBeVisible();
  await expect(page.getByText("Your Google account is not deleted.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Download JSON" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Delete my account permanently" })).toBeEnabled();
  const downloadReady = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download JSON" }).click();
  await expect((await downloadReady).suggestedFilename()).toMatch(/^veda-account-export-\d{4}-\d{2}-\d{2}\.json$/);
});

test("account deletion requires the final browser confirmation", async ({ page }) => {
  await mockWorkspaceApi(page, true);
  await page.goto("/workspace");
  await page.getByRole("button", { name: "Privacy" }).click();

  page.once("dialog", (dialog) => dialog.dismiss());
  await page.getByRole("button", { name: "Delete my account permanently" }).click();
  await expect(page.getByRole("dialog", { name: "Your data, your control." })).toBeVisible();

  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete my account permanently" }).click();
  await expect(page.getByText("Your VEDA Astro account, encrypted profiles, and saved data were permanently deleted.")).toBeVisible();
});

test("regular signed-in users are blocked from the admin dashboard", async ({ page }) => {
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/v1/auth/me") return json(route, { authenticated: true, user: account });
    if (path === "/api/v1/admin/overview") return json(route, { detail: "Admin account is not authorised." }, 403);
    return json(route, { detail: "Unexpected admin request" }, 500);
  });
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "This Google account is not authorised." })).toBeVisible();
});

test("authorised admin can register a reviewed public-domain source", async ({ page }) => {
  let registered = false;
  const adminSource = {
    id: "source-brihat-jataka",
    work_title: "The Brihat Jataka of Varaha Mihira",
    edition: "1885 Foster Press edition",
    text_language: "en",
    source_url: "https://commons.wikimedia.org/wiki/File:example.pdf",
    license_reference: "Verified public-domain record",
    status: "registered",
    chunk_counts: { draft: 0, approved: 0, indexed: 0, rejected: 0 },
  };
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path === "/api/v1/auth/me") return json(route, { authenticated: true, user: { ...account, is_admin: true } });
    if (path === "/api/v1/admin/overview") return json(route, { admin: account, users_total: 1, profiles_total: 0, recent_access: [] });
    if (path === "/api/v1/admin/users") return json(route, { users: [] });
    if (path === "/api/v1/admin/knowledge/sources" && request.method() === "GET") return json(route, { sources: registered ? [adminSource] : [] });
    if (path === "/api/v1/admin/knowledge/sources/approved/brihat-jataka" && request.method() === "POST") {
      registered = true;
      return json(route, adminSource);
    }
    return json(route, { detail: `Unexpected admin request: ${request.method()} ${path}` }, 500);
  });

  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Admin dashboard" })).toBeVisible();
  await expect(page.getByText("No external source is registered yet.")).toBeVisible();
  await page.getByRole("button", { name: "Register Brihat Jataka" }).click();
  await expect(page.getByText("The Brihat Jataka of Varaha Mihira").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Download PDF" })).toBeVisible();
});
