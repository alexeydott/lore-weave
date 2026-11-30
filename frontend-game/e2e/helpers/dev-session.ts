import { test as base, type Page } from '@playwright/test';

// Dev-session fixture for the backend-aware e2e specs.
//
// WHY THIS EXISTS — the two-layer auth trap that made
// `frontend-game-e2e-with-backend` permanently red since it landed
// (2026-11-28; the failure was initially misdiagnosed as a missing
// WebGL path, but the WebGL context is fine in headless chromium):
//
//   1. `/play` sits behind <RequireAuth>, which hydrates SYNCHRONOUSLY
//      from the `lw_auth` localStorage contract (@loreweave/auth-client).
//      A fresh browser context has no session → instant redirect to
//      /login → no canvas, no HUD, no MetadataPanel — every locator
//      behind the gate times out.
//
//   2. `authedJson` is fail-CLOSED: any 401 on an authenticated call
//      triggers a silent refresh against the gateway and, when that
//      fails, `clearAuth()` — wiping even a SEEDED session mid-test
//      (observed live: /v1/me/preferences → refresh 401 → storage
//      cleared → back to the login screen). The smoke job has no
//      gateway, so those endpoints must never be allowed to answer 401.
//
// The fixture seeds a synthetic session BEFORE app scripts run and
// stubs the auth-adjacent endpoints with stable 200s, so the game
// surface under test (tilemap render + HUD + panels) is the only
// moving part. The tilemap bearer stays `SERVICES.devToken`
// (`dev_internal_token`) — matching the CI backend env — and is NOT
// routed here: it must hit the real tilemap-service.
const DEV_TOKEN = 'dev_internal_token';

export async function seedDevSession(page: Page): Promise<void> {
  // Runs before ANY app script on every navigation → RequireAuth hydrates
  // synchronously from storage and never sees the login flash.
  await page.addInitScript(
    ([token]) => {
      localStorage.setItem(
        'lw_auth',
        JSON.stringify({ accessToken: token, refreshToken: token }),
      );
      localStorage.setItem(
        'lw_user',
        JSON.stringify({
          user_id: 'e2e-dev-user',
          email: 'e2e@loreweave.dev',
          display_name: 'E2E Dev',
          email_verified: true,
        }),
      );
    },
    [DEV_TOKEN],
  );

  // authedJson is fail-closed (401 → silent refresh → clearAuth). The
  // gateway is not part of this job's topology, so answer its endpoints
  // here with stable, contract-shaped 200s:
  //   - /v1/me/preferences → { prefs: {} } (server-language pull: cached
  //     language stands)
  //   - /v1/auth/refresh → the same token pair (refreshAccessToken writes
  //     it back; rotation-free by design in the stub)
  //   - /v1/auth/logout → 204 (sign-out in tests stays local)
  await page.route('**/v1/me/preferences**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"prefs":{}}' }),
  );
  await page.route('**/v1/auth/refresh', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ access_token: DEV_TOKEN, refresh_token: DEV_TOKEN }),
    }),
  );
  await page.route('**/v1/auth/logout', (route) => route.fulfill({ status: 204, body: '' }));
}

export const test = base.extend({
  // eslint-disable-next-line no-empty-pattern
  page: async ({ page }, use) => {
    await seedDevSession(page);
    await use(page);
  },
});

export { expect } from '@playwright/test';
