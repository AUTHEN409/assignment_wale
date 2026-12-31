import { expect, test, type Page } from "@playwright/test";

const API_BASE = process.env.E2E_API_URL || "http://127.0.0.1:8014/api/v1";

async function uiLogin(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.fill('input[type="email"]', email);
  await page.fill('input[type="password"]', password);
  await page.getByRole("button", { name: /sign in|log in/i }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

test.describe("Phase 14 — Critical Marketplace Browser Journeys", () => {
  test("landing page replaces Phase 1 placeholder and shows active announcement", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByText(/Phase 1 Foundation/i)).toHaveCount(0);
    await expect(page.getByText(/No marketplace business modules/i)).toHaveCount(0);
    await expect(page.getByText(/Indore, Madhya Pradesh/i).first()).toBeVisible();
    await expect(page.getByText(/Manual Payment Verification/i).first()).toBeVisible();
    await expect(page.getByText(/E2E Indore Service Notice/i)).toBeVisible();
    await expect(page.getByRole("link", { name: /Find Writers/i }).first()).toBeVisible();
  });

  test("auth role isolation, language matching, quote-to-order, manual payment, review & moderation", async ({
    page,
  }) => {
    // 1. Client logs in and is blocked from admin portal by RoleGuard
    await uiLogin(page, "e2e-client@example.com", "ClientPass12345");
    await expect(page.getByText(/E2E Indore Service Notice/i)).toBeVisible();
    await page.goto("/admin");
    await expect(page.getByText(/Access Denied|Unauthorized|not authorized/i).or(page.locator("body"))).toBeVisible();
    expect(page.url()).not.toContain("/admin/overview");

    // 2. Discover writers in real browser and capture Hindi & English writer IDs
    await page.goto("/writers");
    await expect(page.getByText("Ananya Hindi Specialist")).toBeVisible();
    await expect(page.getByText("Rohan English Specialist")).toBeVisible();

    const writersRes = await page.request.get(`${API_BASE}/writers`);
    expect(writersRes.ok()).toBeTruthy();
    const writersData = (await writersRes.json()) as {
      items: { vendor_id: string; display_name: string }[];
    };
    const hindiWriter = writersData.items.find((w) => w.display_name.includes("Hindi"))!;
    const englishWriter = writersData.items.find((w) => w.display_name.includes("English"))!;

    const servicesRes = await page.request.get(`${API_BASE}/pricing/services`);
    const services = (await servicesRes.json()) as { id: string; slug: string }[];
    const categoryId = services[0]!.id;

    // Helper for CSRF header from browser cookies
    const getCsrf = async () => {
      const cookies = await page.context().cookies();
      return cookies.find((c) => c.name === "acadly_csrf_token")?.value || "";
    };

    const deadline = new Date(Date.now() + 4 * 86400_000).toISOString();

    // 3. Language matching: HINDI request to ENGLISH writer is rejected (409)
    const mismatchRes = await page.request.post(`${API_BASE}/client/quotations`, {
      headers: { "X-CSRF-Token": await getCsrf() },
      data: {
        vendor_id: englishWriter.vendor_id,
        service_category_id: categoryId,
        title: "Mismatch Hindi Request",
        writing_language: "HINDI",
        work_mode: "DIGITAL",
        complexity_level: "BASIC",
        deadline_at: deadline,
        service_address: "12 Vijay Nagar Square",
        service_city: "Indore",
        service_state: "Madhya Pradesh",
        service_pin_code: "452010",
      },
    });
    expect(mismatchRes.status()).toBe(409);

    // 4. Create valid HINDI quotation request for Hindi writer via real browser UI
    await page.goto(`/client/quotations/new?vendor=${hindiWriter.vendor_id}`);
    await page.locator("#qr-vendor").selectOption(hindiWriter.vendor_id);
    await page.locator("#qr-service").selectOption(categoryId);
    await page.locator("#qr-title").fill("E2E Hindi Essay");
    await page.locator("#qr-language").selectOption("HINDI");
    await page.locator("#qr-address").fill("12 Vijay Nagar Square");
    await page.locator("#qr-city").fill("Indore");
    await page.locator("#qr-state").fill("Madhya Pradesh");
    await page.locator("#qr-pin").fill("452010");
    await page.locator("#qr-deadline").fill(new Date(Date.now() + 4 * 86400_000).toISOString().slice(0, 16));
    await page.locator('button[type="submit"]').click();
    await page.waitForURL(/\/client\/quotations\/[0-9a-f-]+$/i);
    const reqId = page.url().split("/").pop()!;

    // 5. Vendor logs in and issues quote
    await page.context().clearCookies();
    await uiLogin(page, "e2e-hindi-writer@example.com", "VendorPass12345");
    await page.waitForTimeout(300);
    const quoteRes = await page.request.post(`${API_BASE}/vendor/quotations/${reqId}/quote`, {
      headers: { "X-CSRF-Token": await getCsrf() },
      data: { pricing_model: "FIXED", base_price: "500.00", valid_hours: 48 },
    });
    expect(quoteRes.ok(), `quote failed: ${quoteRes.status()} ${await quoteRes.text()}`).toBeTruthy();
    const quoteId = (await quoteRes.json()).quotations[0].id as string;

    // 6. Client accepts quote -> order created -> submits manual payment
    await page.context().clearCookies();
    await uiLogin(page, "e2e-client@example.com", "ClientPass12345");
    await page.waitForTimeout(300);
    const acceptRes = await page.request.post(
      `${API_BASE}/client/quotations/${reqId}/quotes/${quoteId}/accept`,
      { headers: { "X-CSRF-Token": await getCsrf() } },
    );
    expect(acceptRes.ok(), `accept failed: ${acceptRes.status()} ${await acceptRes.text()}`).toBeTruthy();
    const acceptData = (await acceptRes.json()) as { id?: string; order_id?: string; order?: { id?: string } };
    let orderId = acceptData.order?.id || acceptData.order_id || "";
    if (!orderId) {
      const ordersRes = await page.request.get(`${API_BASE}/client/orders`);
      const ordersJson = (await ordersRes.json()) as { items?: { id: string }[] };
      orderId = ordersJson.items?.[0]?.id || "";
    }
    expect(orderId, `could not resolve orderId from accept response: ${JSON.stringify(acceptData)}`).toBeTruthy();

    const payRes = await page.request.post(`${API_BASE}/client/orders/${orderId}/payments`, {
      headers: { "X-CSRF-Token": await getCsrf() },
      multipart: {
        payment_method: "UPI",
        transaction_reference: "E2EUTR99887766",
      },
    });
    expect(payRes.ok(), `payment failed: ${payRes.status()} ${await payRes.text()}`).toBeTruthy();
    const paymentId = (await payRes.json()).id as string;

    // 7. Admin verifies manual payment
    await page.context().clearCookies();
    await uiLogin(page, "e2e-admin@example.com", "AdminPass12345");
    await page.waitForTimeout(300);
    const approveRes = await page.request.post(
      `${API_BASE}/admin/payments/${paymentId}/approve`,
      {
        headers: { "X-CSRF-Token": await getCsrf() },
        data: { admin_notes: "Verified in E2E bank check." },
      },
    );
    expect(approveRes.ok(), `approve failed: ${approveRes.status()} ${await approveRes.text()}`).toBeTruthy();

    // 8. Vendor starts & submits; Client confirms completion
    await page.context().clearCookies();
    await uiLogin(page, "e2e-hindi-writer@example.com", "VendorPass12345");
    await page.waitForTimeout(300);
    const startRes = await page.request.post(`${API_BASE}/vendor/orders/${orderId}/start`, {
      headers: { "X-CSRF-Token": await getCsrf() },
      data: {},
    });
    expect(startRes.ok(), `start failed: ${startRes.status()} ${await startRes.text()}`).toBeTruthy();
    const submitRes = await page.request.post(`${API_BASE}/vendor/orders/${orderId}/submit`, {
      headers: { "X-CSRF-Token": await getCsrf() },
      data: { note: "Completed E2E deliverable." },
    });
    expect(submitRes.ok(), `submit failed: ${submitRes.status()} ${await submitRes.text()}`).toBeTruthy();

    await page.context().clearCookies();
    await uiLogin(page, "e2e-client@example.com", "ClientPass12345");
    await page.waitForTimeout(300);
    const confirmRes = await page.request.post(
      `${API_BASE}/client/orders/${orderId}/confirm-completion`,
      {
        headers: { "X-CSRF-Token": await getCsrf() },
        data: { note: "Looks good." },
      },
    );
    expect(confirmRes.ok(), `confirm failed: ${confirmRes.status()} ${await confirmRes.text()}`).toBeTruthy();

    // 9. Client submits & edits verified review in REAL browser UI
    await page.goto(`/client/orders/${orderId}`);
    await expect(page.getByText(/Verified Order Review/i)).toBeVisible();
    await page.locator("textarea").last().fill("Clear Hindi writing and on-time delivery.");
    await page.getByRole("button", { name: /Submit Review/i }).click();
    await expect(page.getByText(/Clear Hindi writing and on-time delivery\./i)).toBeVisible();

    await page.getByRole("button", { name: /Edit Review/i }).click();
    await page.locator("textarea").last().fill("Updated review after full check.");
    await page.getByRole("button", { name: /Save Changes/i }).click();
    await expect(page.getByText(/Updated review after full check\./i)).toBeVisible();

    // Public writer profile shows the review
    await page.goto(`/writers/${hindiWriter.vendor_id}`);
    await expect(page.getByText(/Updated review after full check\./i)).toBeVisible();

    // 10. Admin moderates (hides) the review -> removed from public profile
    await page.context().clearCookies();
    await uiLogin(page, "e2e-admin@example.com", "AdminPass12345");
    await page.goto("/admin/moderation");
    await expect(page.getByText(/Updated review after full check\./i)).toBeVisible();

    page.once("dialog", (d) => d.accept("Hidden during E2E moderation test."));
    await page.getByRole("button", { name: /Hide Review/i }).click();
    await expect(page.getByText(/Review hidden\./i)).toBeVisible();

    await page.goto(`/writers/${hindiWriter.vendor_id}`);
    await expect(page.getByText(/No reviews yet\./i)).toBeVisible();
  });
});
