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

test('the default dashboard uses observed GA4 events and links to the fictional revenue scenarios', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Observed GA4 data · 92 days', { exact: true })).toBeVisible();
  await expect(page.locator('#visits')).toHaveText('354,857');
  await expect(page.locator('#abandoners')).toHaveText('2,345');
  await expect(page.locator('#actual')).toHaveText('—');
  await expect(page.locator('#upside-title')).toHaveText('Checkout completion');
  await expect(page.locator('#upside')).toHaveText('53.8%');
  const report = await (await page.request.get('/summary.json')).json();
  expect(report.revenue.orders).toBeNull();
  expect(report.revenue.actual_revenue_usd).toBeNull();
  expect(report.revenue.coverage.eligible_purchase_events).toBe(3044);
  await page.getByRole('link', { name: 'View revenue scenario demo' }).click();
  await expect(page.getByText('Fictional demo data', { exact: true })).toBeVisible();
});
