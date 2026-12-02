# Checkout Compass frontend review

Reviewed on 2 December 2026 against the [published dashboard](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/). The frontend is an interactive, read-only presentation of the ordered GA4 funnel and its revenue assumptions.

## Captured steps

| Step | View and check | Result |
| --- | --- | --- |
| 1 | Open the overview and inspect the source label, filters, and headline figures | Working. The official sample is identified and the recovery figure is labeled as a scenario. |
| 2 | Open Funnel and inspect the selected Purchase stage, drop-off, reported revenue, and recovery controls | Working. The default view shows 2,378 checkout exits and 46.4% checkout drop-off. The scenario and reported revenue have separate labels. |
| 3 | At a 390 × 844 phone viewport, select the Mobile device filter | Working. Landing sessions update to 132,606; the 10% scenario becomes $6,595.34. Cards reflow without document-level horizontal overflow. |

### 1. Overview

![Checkout Compass overview](images/checkout-overview.jpg)

### 2. Funnel and recovery

![Checkout Compass ordered funnel and recovery controls](images/checkout-funnel.jpg)

### 3. Filtered phone view

<img src="images/checkout-mobile.jpg" alt="Checkout Compass with Mobile selected on a phone viewport" width="320">

## Assessment and limits

The frontend covers the central presentation needs of this analytics project: source context, an inspectable funnel, device/channel filters, recovery assumptions, revenue coverage, and aggregate downloads. Selecting 20% recovery on the Mobile cohort updated the scenario to $13,190.68 and updated the screen-reader status message. No browser console errors were observed during the sampled interactions.

The first screen emphasizes the scenario more than the underlying observed revenue. A reviewer should inspect the revenue and coverage section before interpreting that estimate. Filter choices currently reset on a fresh visit; shareable filtered URLs would be a useful later improvement.

The screenshots show observed sample metrics and hypothetical recovery estimates, not a live commerce integration or proven campaign uplift. Labels, status updates, and DOM structure were inspected; this was not a complete screen-reader or accessibility-compliance audit. The [implementation guide](implementation-guide.md) and [official aggregate](../data/ga4_official_aggregate.json) document the analytical scope.
