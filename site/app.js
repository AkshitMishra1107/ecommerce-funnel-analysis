'use strict';

(() => {
  const report = globalThis.checkoutCompassReport;
  const $ = id => document.getElementById(id);
  const write = (id, value) => { $(id).textContent = value; };
  if (!report || report.schema_version !== 1) {
    $('report-error').hidden = false;
    return;
  }

  const number = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 });
  const currency = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 });
  const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 });
  const display = (formatter, value) => value === null || value === undefined ? '—' : formatter.format(value);
  const channel = $('channel');
  const device = $('device');
  const hasRevenue = report.revenue.average_order_value_usd !== null;
  const scenarios = [...document.querySelectorAll('[data-rate]')];
  const stageRows = [];
  let recoveryRate = 0.1;
  let activeStage = Math.max(0, report.stages.findIndex(stage => stage.stage === 'purchase'));

  function child(parent, tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    parent.append(element);
    return element;
  }

  function addOptions(select, field) {
    const values = [...new Set(report.segments.map(segment => segment[field]))].sort();
    for (const value of values) {
      const option = child(select, 'option', '', value);
      option.value = value;
    }
  }

  function setupRows() {
    for (const [index, stage] of report.stages.entries()) {
      const item = child($('funnel-rows'), 'li');
      const button = child(item, 'button');
      button.type = 'button';
      button.addEventListener('click', () => {
        activeStage = index;
        render();
      });
      const heading = child(button, 'span', 'stage-top');
      child(heading, 'strong', '', stage.label);
      const count = child(heading, 'span', 'stage-count');
      const fraction = child(heading, 'span', 'stage-pct');
      const bar = child(button, 'span', 'bar');
      bar.setAttribute('aria-hidden', 'true');
      stageRows.push({ button, count, fraction, fill: child(bar, 'span') });
    }
  }

  function renderSegments(groups) {
    const table = $('segment-rows');
    table.replaceChildren();
    const sorted = [...groups].sort((left, right) => right.stages[0].sessions - left.stages[0].sessions ||
      left.channel.localeCompare(right.channel) || left.device.localeCompare(right.device));
    for (const segment of sorted) {
      const row = child(table, 'tr');
      child(row, 'td', '', `${segment.device} / ${segment.channel}`);
      child(row, 'td', '', number.format(segment.stages[0].sessions));
      child(row, 'td', '', display(percent, segment.stages.at(-1).conversion_rate));
    }
    if (!groups.length) {
      const cell = child(child(table, 'tr'), 'td', '', 'No sessions match these filters.');
      cell.colSpan = 3;
    }
  }

  function render() {
    const groups = report.segments.filter(segment =>
      (!channel.value || segment.channel === channel.value) && (!device.value || segment.device === device.value));
    const selected = channel.value || device.value
      ? globalThis.checkoutCompassRollup(report, groups)
      : report;
    const { stages, revenue } = selected;
    const last = stages.at(-1);
    const scenario = revenue.scenarios.find(item => Number(item.recovery_rate) === recoveryRate);
    write('visits', display(number, stages[0].sessions));
    write('conversion', display(percent, last.conversion_rate));
    write('abandoners', display(number, revenue.checkout_abandoners));
    if (hasRevenue) {
      write('upside', display(currency, scenario?.estimated_revenue_usd));
      write('upside-caption', scenario?.estimated_revenue_usd == null
        ? 'USD amounts unavailable for this selection'
        : `${percent.format(recoveryRate)} recovery scenario`);
    } else {
      const checkout = stages.at(-2).sessions;
      write('upside', display(percent, checkout ? last.sessions / checkout : null));
      write('upside-caption', 'Purchase sessions / checkout sessions');
    }
    write('actual', display(currency, revenue.orders_with_revenue ? revenue.actual_revenue_usd : null));
    write('aov', display(currency, revenue.average_order_value_usd));
    write('recovered-orders', display(number, scenario?.expected_purchase_sessions ?? scenario?.expected_orders));
    const coverage = revenue.coverage;
    if (coverage) write('revenue-coverage',
      `${number.format(coverage.events_with_transaction_id)} of ${number.format(coverage.eligible_purchase_events)} qualifying purchase events have transaction IDs. ` +
      `${number.format(coverage.events_with_usd_amount)} have usable USD amounts.`);

    stages.forEach((stage, index) => {
      const row = stageRows[index];
      row.button.setAttribute('aria-pressed', String(index === activeStage));
      row.count.textContent = number.format(stage.sessions);
      row.fraction.textContent = display(percent, stage.conversion_rate);
      row.fill.style.width = `${100 * (stage.conversion_rate ?? 0)}%`;
    });
    const stage = stages[activeStage];
    write('stage-context', activeStage ? `${stages[activeStage - 1].label} to ${stage.label}` : stage.label);
    write('stage-rate', display(percent, activeStage ? stage.dropoff_rate : stage.conversion_rate));
    write('stage-label', activeStage ? 'Drop-off from previous stage' : 'Share of landing sessions');
    write('stage-sessions', display(number, stage.sessions));
    write('stage-lost', display(number, stage.dropoff_sessions));
    write('stage-share', display(percent, stage.conversion_rate));
    for (const button of scenarios) button.setAttribute('aria-pressed', String(Number(button.dataset.rate) === recoveryRate));
    renderSegments(groups);
    write('report-status', `${number.format(stages[0].sessions)} landing sessions. ${stage.label} selected. ${percent.format(recoveryRate)} recovery scenario.`);
  }

  write('source-badge', report.source.display);
  write('source-attribution', report.source.description);
  if (!hasRevenue) {
    write('upside-title', 'Checkout completion');
    write('recovery-heading', 'Checkout recovery scenarios');
    write('recovery-method', 'Checkout abandoners × assumed recovery rate. The result is an expected count.');
    write('recovery-note', 'Dollar estimates require transaction IDs and confirmed USD order values.');
  }
  if (report.comparison) {
    const comparison = $('comparison-link');
    comparison.href = report.comparison.href;
    comparison.textContent = report.comparison.label;
    comparison.hidden = false;
  }
  if (report.cohort_start && report.cohort_end) write('cohort', `${report.cohort_start} to ${report.cohort_end} UTC`);
  for (const [key, value] of Object.entries(report.quality)) {
    if (typeof value === 'number') {
      child($('quality-stats'), 'dt', '', key.replaceAll('_', ' '));
      child($('quality-stats'), 'dd', '', number.format(value));
    }
  }

  addOptions(channel, 'channel');
  addOptions(device, 'device');
  setupRows();
  channel.addEventListener('change', render);
  device.addEventListener('change', render);
  for (const button of scenarios) {
    button.addEventListener('click', () => {
      recoveryRate = Number(button.dataset.rate);
      render();
    });
  }
  render();
})();
