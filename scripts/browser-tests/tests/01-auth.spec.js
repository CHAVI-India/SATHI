const { test, expect } = require('@playwright/test');
const { readFixture, login } = require('./helpers');

test.describe('patient login', () => {
  test('wrong password shows an error and stays on the login page',
    async ({ page }) => {
      const fixture = readFixture();
      const set = fixture.sets.main;
      await page.goto(fixture.base_url + set.login_url);
      await page.fill('input[name="login"]', set.username);
      await page.fill('input[name="password"]', 'definitely-wrong-password');
      await page.click('button[type="submit"], input[type="submit"]');
      await expect(page).toHaveURL(fixture.base_url + set.login_url);
      // allauth renders the field error in a red div
      // (templates/account/login.html)
      await expect(page.locator('div.text-red-600').first()).toBeVisible();
    });

  test('valid credentials land on the My Questionnaires list',
    async ({ page }) => {
      const fixture = readFixture();
      const set = fixture.sets.main;
      await login(page, set);
      await expect(page).toHaveURL(fixture.base_url + set.list_url);
      await expect(page.locator('text=E2E browser instrument')).toBeVisible();
      await expect(page.locator('text=Available now')).toBeVisible();
      await expect(page.locator('text=Answer Questionnaire')).toBeVisible();
    });
});
