import { expect, test } from "@playwright/test";

const PASSWORD = "StrongPassphrase!2026";

function uniqueEmail(prefix: string, projectName: string): string {
  const rand = Math.random().toString(36).slice(2, 8);
  return `${prefix}.${projectName}.${Date.now()}.${rand}@example.edu`;
}

test.describe("DiaPrevent Real Browser MVP E2E", () => {
  test("full eligible adult lifecycle: auth, consents, BMI assessment, SHAP, refresh, coach, settings, delete", async ({
    page,
  }, testInfo) => {
    const email = uniqueEmail("adult", testInfo.project.name);
    const pageErrors: string[] = [];
    const failedRequests: string[] = [];
    const unexpectedServerErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("requestfailed", (req) => {
      const reason = req.failure()?.errorText ?? "";
      if (reason !== "net::ERR_ABORTED") {
        failedRequests.push(`${req.method()} ${req.url()} (${reason})`);
      }
    });
    page.on("response", (resp) => {
      if (resp.status() >= 500) {
        const isExpectedCoach503 =
          resp.status() === 503 && resp.url().includes("/api/v1/coach/conversations/");
        if (!isExpectedCoach503) {
          unexpectedServerErrors.push(`${resp.status()} ${resp.url()}`);
        }
      }
    });

    // 1. Protected route redirects unauthenticated user to /auth
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/auth$/);

    // Verify no horizontal overflow on Auth view
    const overflowAuth = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflowAuth).toBe(false);

    // Verify invalid login shows accessible alert cleanly
    await page.getByLabel("Email Address").fill("nobody@example.edu");
    await page.getByLabel("Password").fill("WrongPassword!999");
    const signInFormButtons = page.getByRole("button", { name: /^Sign In$/i });
    await signInFormButtons.last().click();
    await expect(page.getByRole("alert")).toBeVisible();

    // 2. Registration onboarding: zero pre-checked consents
    await page.getByRole("button", { name: /Create Account/i }).click();
    const checkboxes = page.getByRole("checkbox");
    expect(await checkboxes.count()).toBe(3);
    for (let i = 0; i < 3; i += 1) {
      await expect(checkboxes.nth(i)).not.toBeChecked();
    }

    await page.getByLabel("Email Address").fill(email);
    await page.getByLabel(/Display Name/i).fill("E2E Browser User");
    await page.getByLabel(/Password \(12–128 characters\)/i).fill(PASSWORD);
    // Accept only Privacy Policy initially
    await checkboxes.nth(0).check();
    await page.getByRole("button", { name: /^Create Account$/i }).last().click();

    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByText(/Welcome, E2E Browser User/i)).toBeVisible();

    // 3. Browser storage audit: access token stays strictly out of localStorage & sessionStorage
    const storageCounts = await page.evaluate(() => ({
      local: window.localStorage.length,
      session: window.sessionStorage.length,
    }));
    expect(storageCounts).toEqual({ local: 0, session: 0 });

    // Empty dashboard state shows 0 assessments cleanly
    await expect(page.getByText(/No assessment completed yet/i)).toBeVisible();

    // Check skip-to-main-content keyboard link & responsive overflow across required breakpoints (`desktop` only)
    if (testInfo.project.name === "chromium-desktop") {
      const viewports = [
        { width: 1440, height: 900 },
        { width: 768, height: 1024 },
        { width: 360, height: 800 },
        { width: 1280, height: 800 },
      ];
      for (const vp of viewports) {
        await page.setViewportSize(vp);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth > window.innerWidth
        );
        expect(overflow, `Overflow at ${vp.width}x${vp.height}`).toBe(false);
      }
      await page.locator("body").focus();
      await page.keyboard.press("Tab");
      const firstFocusedHref = await page.evaluate(
        () => (document.activeElement as HTMLAnchorElement | null)?.getAttribute("href") ?? ""
      );
      expect(firstFocusedHref).toBe("#main-content");
    }

    // 4. Reload restores session via HttpOnly refresh cookie cleanly
    await page.reload();
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByText(/Welcome, E2E Browser User/i)).toBeVisible();

    // Verify expired/cleared session cookie redirects safely back to /auth on reload, then re-authenticate
    await page.context().clearCookies();
    await page.reload();
    await expect(page).toHaveURL(/\/auth$/);
    await page.getByLabel("Email Address").fill(email);
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("button", { name: /^Sign In$/i }).last().click();
    await expect(page).toHaveURL(/\/dashboard$/);

    // 5. Navigate via primary nav link to Assessment Wizard -> blocked until Research ML Disclaimer is accepted
    const nav = page.getByRole("navigation", { name: "Primary Navigation" });
    await nav.getByRole("link", { name: "Research Check" }).click();
    await expect(page).toHaveURL(/\/assessment\/new$/);
    await expect(page.getByText(/Research ML Consent Required/i)).toBeVisible();
    await page.getByRole("button", { name: /Accept Research ML Disclaimer/i }).click();

    // Form unlocks: test Imperial & Metric BMI calculation + keyboard focus + validation
    await expect(page.getByRole("button", { name: /Imperial \(ft\/in \/ lbs\)/i })).toBeVisible();
    await page.getByRole("button", { name: /Imperial \(ft\/in \/ lbs\)/i }).click();
    await page.getByLabel("Weight (lbs)").fill("200");
    await page.getByRole("button", { name: /Compute Rounded BMI/i }).click();
    await expect(page.getByRole("button", { name: /Compute Rounded BMI \(31\)/i })).toBeVisible();

    await page.getByRole("button", { name: /Metric \(cm \/ kg\)/i }).click();
    await page.getByLabel("Height (cm)").fill("172");
    await page.getByLabel("Weight (kg)").fill("84");
    await page.getByRole("button", { name: /Compute Rounded BMI/i }).click();
    await expect(page.getByRole("button", { name: /Compute Rounded BMI \(28\)/i })).toBeVisible();

    // Check keyboard navigation advances focus cleanly
    await page.getByLabel("Height (cm)").focus();
    await page.keyboard.press("Tab");
    const activeId = await page.evaluate(() => document.activeElement?.id ?? "");
    expect(activeId).toBe("bmi-weight-kg");

    // Verify numeric field validation rejects out-of-range days cleanly without cursor-zeroing bug
    const mentInput = page.locator("#field-MentHlth");
    await mentInput.fill("99");
    await expect(page.getByText(/Enter a whole number between 0 and 30/i)).toBeVisible();
    await mentInput.fill("2");
    await expect(page.getByText(/Enter a whole number between 0 and 30/i)).toHaveCount(0);

    // Submit real 21-item assessment to verified XGBoost Primary C backend
    await page.getByRole("button", { name: /Submit Experimental Assessment/i }).click();
    await expect(page).toHaveURL(/\/assessments\/[0-9a-f-]+$/);
    await expect(page.getByText(/Your model output/i).first()).toBeVisible();
    await expect(page.getByText(/Meets Research|Below Research/i).first()).toBeVisible();
    await expect(
      page.getByRole("heading", { name: /Actual Model Output and Research Threshold Comparison/i })
    ).toBeVisible();
    const initialExactOutput = (
      await page.getByTestId("research-model-output-exact").innerText()
    ).trim();
    const parsedOutput = Number(initialExactOutput);
    expect(Number.isFinite(parsedOutput) && parsedOutput >= 0 && parsedOutput <= 1).toBe(true);
    await expect(
      page.getByText(/model's estimated probability of the combined self-reported diabetes\/prediabetes/i)
    ).toBeVisible();
    await expect(page.getByRole("heading", { name: /What Influenced Your Result\?/i })).toBeVisible();
    await expect(page.getByText(/Top Local Survey Feature Contributions \(SHAP\)/i)).toBeVisible();
    await expect(page.getByRole("heading", { name: /What Should You Do Next\?/i })).toBeVisible();
    await expect(page.getByRole("heading", { name: /Scientific Limitations and Research Details/i })).toBeVisible();
    await expect(page.getByText(/does not rule out prediabetes/i).first()).toBeVisible();

    // Ensure U3 compliance: never render predicted_probability in visible DOM
    const bodyText = await page.locator("body").innerText();
    expect(bodyText).not.toContain("predicted_probability");

    // Reload saved assessment detail page -> persists exact research_model_output and 21 decoded answers
    await page.reload();
    await expect(page.getByTestId("research-model-output-exact")).toHaveText(initialExactOutput);
    await expect(page.getByRole("heading", { name: /Your Submitted Health Information/i })).toBeVisible();
    await expect(page.getByText("21 / 21 answers recorded")).toBeVisible();
    await expect(page.getByText(/Saved Survey Input Snapshot/i)).toBeVisible();
    const resultOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(resultOverflow, "Assessment detail overflow").toBe(false);

    // Toggle Dark theme right on assessment result page and confirm clean dark rendering
    await page.getByRole("radio", { name: "Dark theme" }).click();
    await expect(page.locator("html")).toHaveClass(/\bdark\b/);
    const resultDarkOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(resultDarkOverflow, "Assessment detail dark mode overflow").toBe(false);
    await page.getByRole("radio", { name: "System theme" }).click();

    // Dashboard now reflects 1 completed assessment
    await nav.getByRole("link", { name: "Dashboard", exact: true }).click();
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByText(/Recent Assessment History/i)).toBeVisible();

    // 6. AI Coach: explicit consent prompt -> emergency triage -> fail-closed 503 when LLM_PROVIDER=none
    await nav.getByRole("link", { name: "AI Health Coach" }).click();
    await expect(page).toHaveURL(/\/coach$/);
    await expect(page.getByText(/AI Coach Consent Required/i)).toBeVisible();
    await page.getByRole("button", { name: /Accept AI Coach Disclaimer/i }).click();
    await page.getByRole("button", { name: /New Conversation/i }).click();

    // Verify educational starter topic populates input without auto-sending
    await page.getByRole("button", { name: /What blood tests do clinicians use/i }).click();
    await expect(page.getByLabel("Educational health question")).toHaveValue(/blood tests/i);

    await page.getByLabel("Educational health question").fill("I have sudden chest pain and shortness of breath.");
    await page.getByRole("button", { name: /^Send$/i }).click();
    await expect(page.getByText(/Urgent Safety Guidance Triggered/i)).toBeVisible();
    await expect(page.getByRole("link", { name: /WHO Diabetes Key Facts/i })).toBeVisible();

    // Normal question hits unconfigured LLM -> graceful 503 alert banner with Retry Send button
    await page.getByLabel("Educational health question").fill("What exercises support healthy blood sugar?");
    await page.getByRole("button", { name: /^Send$/i }).click();
    await expect(page.getByRole("alert")).toContainText(/not configured|unavailable/i);
    await expect(page.getByRole("button", { name: /Retry Send/i })).toBeVisible();

    // 7. Settings: profile update + consent revocation blocks assessment + JSON export + account deletion
    await nav.getByRole("link", { name: "Profile & Privacy" }).click();
    await expect(page).toHaveURL(/\/settings$/);
    const overflowSettings = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflowSettings).toBe(false);

    await page.getByLabel("Display Name").fill("Updated Browser User");
    await page.getByLabel("Default Survey Age Bracket").selectOption("7");
    await page.getByLabel("Default Survey Sex Code").selectOption("0");
    await page.getByRole("button", { name: /^Save Profile$/i }).click();
    await expect(page.getByText(/Profile and pathway settings updated/i)).toBeVisible();

    // Revoke research_ml_disclaimer (2nd consent block)
    await page.getByRole("button", { name: /^Revoke$/i }).nth(1).click();
    await expect(page.getByText(/Recorded research_ml_disclaimer: Revoked/i)).toBeVisible();

    await nav.getByRole("link", { name: "Research Check" }).click();
    await expect(page).toHaveURL(/\/assessment\/new$/);
    await expect(page.getByText(/Research ML Consent Required/i)).toBeVisible();

    // Privacy export triggers downloadable JSON file
    await nav.getByRole("link", { name: "Profile & Privacy" }).click();
    await expect(page).toHaveURL(/\/settings$/);
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /Download Privacy Export/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toBe("diaprevent-data-export.json");

    // Verify destructive deletion requires explicit confirmation checkbox alongside password
    const deleteBtn = page.getByRole("button", { name: /Permanently Delete Account/i });
    await expect(deleteBtn).toBeDisabled();
    await page.getByLabel(/Current Password Confirmation/i).fill(PASSWORD);
    await expect(deleteBtn).toBeDisabled();
    await page.getByLabel(/I understand this permanently deletes my account/i).check();
    await expect(deleteBtn).toBeEnabled();
    await deleteBtn.click();
    await expect(page).toHaveURL(/\/auth$/);

    expect(pageErrors).toEqual([]);
    expect(failedRequests).toEqual([]);
    expect(unexpectedServerErrors).toEqual([]);
  });

  test("enforces ineligible pathways in UI for under-18, unsure, prediabetes, and diagnosed cohorts", async ({
    page,
  }, testInfo) => {
    const cohorts: Array<{ isAdult: boolean; status: string; expectedBanner: RegExp }> = [
      { isAdult: false, status: "none", expectedBanner: /Youth & Guardian Educational Pathway \(Adult ML Disabled\)/i },
      { isAdult: true, status: "unsure", expectedBanner: /Status Clarification Pathway \(Experimental Screening Disabled\)/i },
      { isAdult: true, status: "prediabetes", expectedBanner: /Known Prediabetes Support Pathway \(Experimental Screening Disabled\)/i },
      { isAdult: true, status: "diagnosed_type2", expectedBanner: /Diagnosed Care Support Pathway \(Experimental Screening Disabled\)/i },
    ];

    await page.goto("/auth");
    for (const cohort of cohorts) {
      const email = uniqueEmail(`cohort_${cohort.status}`, testInfo.project.name);
      await page.getByRole("button", { name: /Create Account/i }).click();
      await page.getByLabel("Email Address").fill(email);
      await page.getByLabel(/Password \(12–128 characters\)/i).fill(PASSWORD);
      if (!cohort.isAdult) {
        await page.getByLabel(/I am under 18/i).check();
      }
      await page.getByLabel("Current Diabetes Care Status").selectOption(cohort.status);
      const checkboxes = page.getByRole("checkbox");
      await checkboxes.nth(0).check();
      await checkboxes.nth(1).check();
      await page.getByRole("button", { name: /^Create Account$/i }).last().click();

      await expect(page).toHaveURL(/\/dashboard$/);
      await expect(page.getByText(cohort.expectedBanner)).toBeVisible();
      await expect(page.getByRole("link", { name: /New 21-Item Research Assessment/i })).toHaveCount(0);

      await page.getByRole("navigation", { name: "Primary Navigation" }).getByRole("link", { name: "Research Check" }).click();
      await expect(page).toHaveURL(/\/assessment\/new$/);
      await expect(page.getByText(cohort.expectedBanner)).toBeVisible();
      await expect(page.getByRole("button", { name: /Submit Experimental Assessment/i })).toHaveCount(0);

      await page.getByRole("button", { name: /Sign Out/i }).click();
      await expect(page).toHaveURL(/\/auth$/);
    }
  });

  test("persists light/dark/system themes without flash, overflow, or console errors across pages", async ({
    page,
  }, testInfo) => {
    const pageErrors: string[] = [];
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        const text = msg.text();
        // Initial unauthenticated /auth/refresh 401 is expected before login
        if (!text.includes("401")) {
          consoleErrors.push(text);
        }
      }
    });

    await page.goto("/auth");
    await expect(page.getByRole("radio", { name: "System theme" })).toHaveAttribute(
      "aria-checked",
      "true"
    );

    await page.getByRole("radio", { name: "Dark theme" }).click();
    await expect(page.locator("html")).toHaveClass(/\bdark\b/);
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    const darkBg = await page.evaluate(
      () => getComputedStyle(document.querySelector(".dp-canvas")!).backgroundColor
    );
    expect(darkBg).toBe("rgb(11, 17, 32)");

    const authOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(authOverflow).toBe(false);

    // Reload and confirm dark class & persisted preference survive immediately
    await page.reload();
    await expect(page.locator("html")).toHaveClass(/\bdark\b/);
    await expect(page.getByRole("radio", { name: "Dark theme" })).toHaveAttribute(
      "aria-checked",
      "true"
    );

    // Create user and walk through authenticated views in Dark mode
    const email = uniqueEmail("theme", testInfo.project.name);
    await page.getByRole("button", { name: /Create Account/i }).click();
    await page.getByLabel("Email Address").fill(email);
    await page.getByLabel(/Password \(12–128 characters\)/i).fill(PASSWORD);
    const checkboxes = page.getByRole("checkbox");
    for (let i = 0; i < 3; i += 1) {
      await checkboxes.nth(i).check();
    }
    await page.getByRole("button", { name: /^Create Account$/i }).last().click();
    await expect(page).toHaveURL(/\/dashboard$/);

    const routesToCheck = [
      { link: "Dashboard", url: /\/dashboard$/ },
      { link: "Research Check", url: /\/assessment\/new$/ },
      { link: "AI Health Coach", url: /\/coach$/ },
      { link: "Profile & Privacy", url: /\/settings$/ },
    ];
    const nav = page.getByRole("navigation", { name: "Primary Navigation" });
    for (const r of routesToCheck) {
      await nav.getByRole("link", { name: r.link }).click();
      await expect(page).toHaveURL(r.url);
      await expect(page.locator("html")).toHaveClass(/\bdark\b/);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflow, `Dark mode horizontal overflow on ${r.link}`).toBe(false);
    }

    // Verify Settings Appearance section and Header toggle stay synchronized
    const settingsGroup = page.getByRole("radiogroup", { name: "Appearance theme" });
    await settingsGroup.getByRole("radio", { name: /Light/i }).click();
    await expect(page.locator("html")).not.toHaveClass(/\bdark\b/);
    await expect(page.getByRole("radio", { name: "Light theme" })).toHaveAttribute(
      "aria-checked",
      "true"
    );

    const lightBg = await page.evaluate(
      () => getComputedStyle(document.querySelector(".dp-canvas")!).backgroundColor
    );
    expect(lightBg).toBe("rgb(248, 250, 252)");

    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });
});
