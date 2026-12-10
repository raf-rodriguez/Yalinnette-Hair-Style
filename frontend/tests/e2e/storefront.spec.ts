import { expect, test } from "@playwright/test";

const PASSWORD = process.env.E2E_PASSWORD ?? "";
const CUSTOMER = "e2e.pw.customer@example.test";
const ADMIN = "e2e.pw.admin@example.test";

test.describe("public storefront", () => {
  test("catalog lists products A→Z and out-of-stock items are grayscale with Request product", async ({ page }) => {
    await page.goto("/products");
    await expect(page.locator("article").first()).toBeVisible();
    const names = await page.locator("article h3").allInnerTexts();
    expect(names.length).toBeGreaterThan(0);
    expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b, "es", { sensitivity: "base" })));
    const soldOut = page.locator("article", { hasText: "Agotado" }).first();
    await expect(soldOut.getByRole("button", { name: "Solicitar producto" })).toBeVisible();
    await expect(soldOut.locator("img").first()).toHaveClass(/img-soldout/);
    await expect(page.locator("article", { hasText: "Agotado" }).getByRole("button", { name: "Añadir al carrito" })).toHaveCount(0);
  });

  test("security headers are present", async ({ request }) => {
    const res = await request.get("/products");
    const h = res.headers();
    expect(h["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(h["x-frame-options"]).toBe("DENY");
    expect(h["x-content-type-options"]).toBe("nosniff");
    expect(h["x-powered-by"]).toBeUndefined();
  });

  test("protected pages redirect anonymous visitors to sign in", async ({ page }) => {
    await page.goto("/orders");
    await expect(page).toHaveURL(/\/login\?next=%2Forders/);
  });
});

// Tagged @auth: run on one project only, so the real login rate limit (10/min) is not exhausted by the suite.
test.describe("authentication @auth", () => {
  test("registration enforces the password policy on the client", async ({ page }) => {
    await page.goto("/register");
    await page.getByLabel("Contraseña", { exact: true }).fill("short");
    await expect(page.getByText("Al menos 12 caracteres (pendiente)")).toBeAttached();
    await page.getByRole("button", { name: "Crear cuenta" }).click();
    await expect(page.getByText("La contraseña no cumple los requisitos.")).toBeVisible();
  });

  test("customer signs in, adds to cart and the header counter updates", async ({ page }) => {
    test.skip(!PASSWORD, "E2E_PASSWORD not set");
    await page.goto("/login");
    await page.getByLabel("Correo electrónico").fill(CUSTOMER);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
    await expect(page).toHaveURL(/\/dashboard/);
    await page.request.delete("/api/cart/", { headers: { "X-CSRFToken": (await page.context().cookies()).find((c) => c.name === "yb_csrftoken")?.value ?? "" } });
    await page.goto("/products");
    await page.locator("article", { hasText: "Disponible" }).first().getByRole("button", { name: "Añadir al carrito" }).click();
    await expect(page.getByRole("link", { name: /Carrito, 1 artículo/ })).toBeVisible();
    const cookies = await page.context().cookies();
    expect(cookies.find((c) => c.name === "yb_session")?.httpOnly).toBe(true);
    expect(await page.evaluate(() => Object.keys(localStorage))).not.toContain("yb_session");
  });

  test("customer credentials are rejected on the admin portal", async ({ page }) => {
    test.skip(!PASSWORD, "E2E_PASSWORD not set");
    await page.goto("/admin/login");
    await page.getByLabel("Correo electrónico").fill(CUSTOMER);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
    await expect(page.getByText("Correo o contraseña incorrectos.")).toBeVisible();
    await expect(page).toHaveURL(/\/admin\/login/);
  });

  test("administrator without MFA is forced to enrol before using the portal", async ({ page }) => {
    test.skip(!PASSWORD, "E2E_PASSWORD not set");
    await page.goto("/admin/login");
    await page.getByLabel("Correo electrónico").fill(ADMIN);
    await page.getByLabel("Contraseña", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Iniciar sesión", exact: true }).click();
    await expect(page).toHaveURL(/\/admin\/settings\/security\?enrol=1/);
    await expect(page.getByText("La autenticación de múltiples factores es obligatoria para administradores.")).toBeVisible();
    const res = await page.request.get("/api/admin/dashboard/");
    expect(res.status()).toBe(403);
    expect((await res.json()).code).toBe("mfa_enrollment_required");
    await page.goto("/admin/orders");
    await expect(page).toHaveURL(/\/admin\/settings\/security/);
  });
});
