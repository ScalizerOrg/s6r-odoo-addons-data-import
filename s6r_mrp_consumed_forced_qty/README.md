# S6R Manufacturing Order Consumed Forced Qty

## Features

- Adds a **Forced Consumed Qty** column on the components of manufacturing orders: quantity already consumed outside
  Odoo (legacy system, other manufacturing order...).
- The forced quantity is deducted from the quantity to consume. On a confirmed order, the pending components picking is
  reduced accordingly (standard behaviour of a change of quantity to consume).
- No stock move, valuation or analytic cost for the forced quantity; it is not included in the cost of the order.
- The forced quantity is added to the consumed quantity in the consumption check when the order is done: no warning if
  the total matches the bill of materials.
- The forced quantity is kept deducted when a draft order is recomputed from its bill of materials and when the quantity
  to produce is changed.
- The field can be imported (CSV import, data import scripts) to take over the work in progress of a legacy system.

Limits: no forced quantity on kit components; on a partial production with backorder, the forced quantity stays on the
original order.

## Usage

1. Open a manufacturing order, tab *Components*.
2. Enter the quantity already consumed in *Forced Consumed Qty*: *To Consume* is decreased accordingly.
3. Produce the order as usual.

## Authors

- Scalizer

## Maintainers

This module is maintained by [Scalizer](https://www.scalizer.fr).

![Scalizer](static/description/logo.png)
