'use strict';

function roundedDollars(numerator, denominator) {
  if (denominator === 0n) return null;
  const cents = numerator / denominator;
  const remainder = numerator % denominator;
  return Number(cents + (remainder * 2n >= denominator ? 1n : 0n)) / 100;
}

globalThis.checkoutCompassRollup = function rollup(report, segments) {
  const sum = (items, select) => items.reduce((total, item) => total + (select(item) ?? 0), 0);
  const counts = report.stages.map((_, index) => sum(segments, segment => segment.stages[index].sessions));
  const ratio = (part, whole) => whole ? part / whole : null;
  const stages = report.stages.map((stage, index) => {
    const previous = index ? counts[index - 1] : null;
    const dropoff = previous === null ? null : previous - counts[index];
    return {
      ...stage,
      sessions: counts[index],
      conversion_rate: ratio(counts[index], counts[0]),
      dropoff_sessions: dropoff,
      dropoff_rate: previous === null ? null : ratio(dropoff, previous),
    };
  });
  const ordersWithRevenue = sum(segments, segment => segment.revenue.orders_with_revenue);
  const observedCents = segments.reduce((total, segment) =>
    total + BigInt(Math.round((segment.revenue.actual_revenue_usd ?? 0) * 100)), 0n);
  const coverage = Object.fromEntries(
    ['eligible_purchase_events', 'events_with_transaction_id', 'events_with_usd_amount']
      .map(key => [key, sum(segments, segment => segment.revenue.coverage?.[key])]),
  );
  const abandoners = sum(segments, segment => segment.revenue.checkout_abandoners);
  const knownOrders = sum(segments, segment => segment.revenue.orders);
  const unknownOrderIds = coverage.eligible_purchase_events > 0 && coverage.events_with_transaction_id === 0;
  const revenue = {
    orders: unknownOrderIds ? null : knownOrders,
    orders_with_revenue: ordersWithRevenue,
    actual_revenue_usd: unknownOrderIds || (knownOrders > 0 && ordersWithRevenue === 0)
      ? null : Number(observedCents) / 100,
    average_order_value_usd: roundedDollars(observedCents, BigInt(ordersWithRevenue)),
    checkout_abandoners: abandoners,
    coverage,
    scenarios: report.revenue.scenarios.map(({ recovery_rate }) => {
      const ratePercent = Math.round(recovery_rate * 100);
      const expectedSessions = abandoners * ratePercent / 100;
      return {
        recovery_rate,
        expected_purchase_sessions: expectedSessions,
        expected_orders: expectedSessions,
        estimated_revenue_usd: roundedDollars(
          observedCents * BigInt(abandoners) * BigInt(ratePercent), BigInt(ordersWithRevenue) * 100n,
        ),
      };
    }),
  };
  return { stages, revenue };
};
