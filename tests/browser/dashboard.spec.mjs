import { expect, test } from '@playwright/test';

test('users can inspect checkouts and compare revenue scenarios', async ({ page }) => {
  await page.goto('/demo/');
  await expect(page.getByText('Fictional demo data', { exact: true })).toBeVisible();
  await expect(page.locator('#visits')).toHaveText('12,000');
  await expect(page.locator('#abandoners')).toHaveText('818');
  await expect(page.locator('#upside')).toHaveText('$5,296.95');
  await page.getByRole('button', { name: '20% recovery', exact: true }).click();
  await expect(page.locator('#upside')).toHaveText('$10,593.91');
  await page.getByRole('button', { name: /Add to cart/ }).click();
  await expect(page.locator('#stage-rate')).toHaveText('66.2%');
});

test('device filters and the downloadable report work at phone width', async ({ page, request }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/demo/');
  await page.getByLabel('Device').selectOption('Mobile');
  await expect(page.locator('#visits')).toHaveText('8,073');
  await expect(page.locator('#abandoners')).toHaveText('563');
  await expect(page.getByRole('row', { name: /Mobile \/ Organic Search/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  const downloadUrl = await page.getByRole('link', { name: 'Download report' }).evaluate(link => link.href);
  const response = await request.get(downloadUrl);
  expect(response.ok()).toBe(true);
  expect((await response.json()).revenue.actual_revenue_usd).toBe(49990.8);
});

test('the primary report uses official observed orders and revenue', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Google GA4 sample data', { exact: true })).toBeVisible();
  await expect(page.locator('#visits')).toHaveText('333,683');
  await expect(page.locator('#abandoners')).toHaveText('2,378');
  await expect(page.locator('#actual')).toHaveText('$195,658.00');
  await expect(page.locator('#upside')).toHaveText('$17,099.40');
  await expect(page.locator('#revenue-coverage')).toContainText('2,763 of 3,063');
  const report = await (await page.request.get('/summary.json')).json();
  expect(report.revenue.orders).toBe(2721);
  expect(report.revenue.actual_revenue_usd).toBe(195658);
  expect(report.revenue.coverage.eligible_purchase_events).toBe(3063);
  await page.getByRole('link', { name: 'View revenue scenario demo' }).click();
  await expect(page.getByText('Fictional demo data', { exact: true })).toBeVisible();
});
