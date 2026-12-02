'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
require('../site/rollup.js');

const report = {
  stages: [{ stage: 'landing' }, { stage: 'checkout' }, { stage: 'purchase' }],
  revenue: { scenarios: [{ recovery_rate: 0.1 }] },
};
const segment = (visits, checkouts, purchases, amount, orders) => ({
  stages: [visits, checkouts, purchases].map(sessions => ({ sessions })),
  revenue: { actual_revenue_usd: amount, orders_with_revenue: orders, orders,
    checkout_abandoners: checkouts - purchases },
});

test('rollup weights rates and order value by their original denominators', () => {
  const result = globalThis.checkoutCompassRollup(report, [segment(80, 40, 20, 800, 20), segment(20, 10, 2, 200, 2)]);
  assert.equal(result.stages[2].conversion_rate, 0.22);
  assert.equal(result.stages[2].dropoff_rate, 0.56);
  assert.equal(result.revenue.average_order_value_usd, 45.45);
  assert.equal(result.revenue.scenarios[0].estimated_revenue_usd, 127.27);
});

test('empty selections do not invent rates, order value or estimates', () => {
  const result = globalThis.checkoutCompassRollup(report, []);
  assert.equal(result.stages[0].sessions, 0);
  assert.equal(result.stages[2].conversion_rate, null);
  assert.equal(result.revenue.average_order_value_usd, null);
  assert.equal(result.revenue.scenarios[0].estimated_revenue_usd, null);
});

test('currency ties round half up consistently with the Python report', () => {
  const average = globalThis.checkoutCompassRollup(report, [segment(10, 3, 2, 20.15, 2)]);
  assert.equal(average.revenue.average_order_value_usd, 10.08);
  const estimate = globalThis.checkoutCompassRollup(report, [segment(50, 36, 1, 10.01, 1)]);
  assert.equal(estimate.revenue.scenarios[0].estimated_revenue_usd, 35.04);
});

test('missing purchase identifiers and amounts remain unknown after filtering', () => {
  const unknown = segment(10, 5, 2, null, 0);
  unknown.revenue.orders = null;
  unknown.revenue.coverage = {
    eligible_purchase_events: 2,
    events_with_transaction_id: 0,
    events_with_usd_amount: 0,
  };
  const result = globalThis.checkoutCompassRollup(report, [unknown]);
  assert.equal(result.revenue.orders, null);
  assert.equal(result.revenue.actual_revenue_usd, null);
  assert.equal(result.revenue.scenarios[0].expected_purchase_sessions, 0.3);
});

test('known orders attributed elsewhere preserve a zero segment total', () => {
  const duplicate = segment(10, 5, 2, 0, 0);
  duplicate.revenue.coverage = {
    eligible_purchase_events: 2,
    events_with_transaction_id: 2,
    events_with_usd_amount: 2,
  };
  const result = globalThis.checkoutCompassRollup(report, [duplicate]);
  assert.equal(result.revenue.orders, 0);
  assert.equal(result.revenue.actual_revenue_usd, 0);
});
