'use strict';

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
  const dollars = value => Math.round((value + Number.EPSILON) * 100) / 100;
  const ordersWithRevenue = sum(segments, segment => segment.revenue.orders_with_revenue);
  const observed = dollars(sum(segments, segment => segment.revenue.actual_revenue_usd));
  const average = ratio(observed, ordersWithRevenue);
  const abandoners = sum(segments, segment => segment.revenue.checkout_abandoners);
  const revenue = {
    orders: sum(segments, segment => segment.revenue.orders),
    orders_with_revenue: ordersWithRevenue,
    actual_revenue_usd: observed,
    average_order_value_usd: average === null ? null : dollars(average),
    checkout_abandoners: abandoners,
    scenarios: report.revenue.scenarios.map(({ recovery_rate }) => ({
      recovery_rate,
      expected_orders: dollars(abandoners * recovery_rate),
      estimated_revenue_usd: average === null ? null : dollars(abandoners * recovery_rate * average),
    })),
  };
  return { stages, revenue };
};
