# Copyright 2026 Scalizer (<https://www.scalizer.fr>)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import fields, models
from odoo.exceptions import UserError


class StockMove(models.Model):
    _inherit = "stock.move"

    qty_consumed_forced = fields.Float(
        string="Forced Consumed Qty",
        help="Quantity already consumed outside Odoo (legacy system, other manufacturing order...). "
        "It is deducted from the quantity to consume, without stock move, valuation or analytic cost.",
        digits="Product Unit",
        copy=False,
    )

    def _get_picked_qty_for_forced_check(self):
        """Return the quantity of the move already picked, in the unit of the move.

        :return: picked quantity
        :rtype: float
        """
        self.ensure_one()
        return sum(
            ml.uom_id._compute_quantity(ml.quantity, self.uom_id, round=False)
            for ml in self.move_line_ids
            if ml.picked
        )

    def _check_qty_consumed_forced(self, forced_qty, demand_qty):
        """Check that a forced consumed quantity can be set on the move.

        :param float forced_qty: new forced consumed quantity
        :param float demand_qty: resulting quantity to consume
        :raises UserError: if the move is done or cancelled, if the forced quantity is negative,
            if it exceeds the remaining quantity to consume or if the component is a kit
        """
        self.ensure_one()
        product_name = self.product_id.display_name
        if self.state in ("done", "cancel"):
            raise UserError(
                self.env._(
                    "The forced consumed quantity of %(product)s cannot be changed on a done or cancelled move.",
                    product=product_name,
                )
            )
        if self.uom_id.compare(forced_qty, 0) < 0:
            raise UserError(
                self.env._(
                    "The forced consumed quantity of %(product)s cannot be negative.",
                    product=product_name,
                )
            )
        if self.uom_id.compare(demand_qty, 0) < 0 or self.uom_id.compare(
            demand_qty, self._get_picked_qty_for_forced_check()
        ) < 0:
            raise UserError(
                self.env._(
                    "The forced consumed quantity of %(product)s exceeds the remaining quantity to consume.",
                    product=product_name,
                )
            )
        if forced_qty and self.state == "draft" and self.product_id:
            kit_bom = self.env["mrp.bom"].sudo()._bom_find(
                self.product_id, company_id=self.company_id.id, bom_type="phantom"
            )[self.product_id]
            if kit_bom:
                raise UserError(
                    self.env._(
                        "A forced consumed quantity cannot be set on the kit %(product)s.",
                        product=product_name,
                    )
                )

    def write(self, vals):
        """Deduct the change of forced consumed quantity from the quantity to consume.

        When ``product_uom_qty`` is not written with it, the quantity to consume of each move
        is decreased (or increased) by the change of the forced consumed quantity. On a
        confirmed manufacturing order, the standard ``write`` of ``mrp`` then updates the
        pending components picking.
        """
        if "qty_consumed_forced" not in vals:
            return super().write(vals)
        new_forced = vals["qty_consumed_forced"] or 0.0
        if "product_uom_qty" in vals:
            for move in self:
                move._check_qty_consumed_forced(new_forced, vals["product_uom_qty"])
            return super().write(vals)
        for move in self:
            if move.uom_id.compare(new_forced, move.qty_consumed_forced) == 0:
                super(StockMove, move).write(vals)
                continue
            demand = move.product_uom_qty + move.qty_consumed_forced - new_forced
            move._check_qty_consumed_forced(new_forced, demand)
            super(StockMove, move).write(dict(vals, product_uom_qty=demand))
        return True

    def copy_data(self, default=None):
        """Copy the full quantity of the component when the forced consumed quantity is not copied.

        :param dict default: default values of the copy
        :return: list of values of the copies
        :rtype: list
        """
        vals_list = super().copy_data(default=default)
        if default and "product_uom_qty" in default:
            return vals_list
        for move, vals in zip(self, vals_list, strict=True):
            if move.raw_material_production_id and move.qty_consumed_forced:
                vals["product_uom_qty"] = vals.get("product_uom_qty", 0.0) + move.qty_consumed_forced
        return vals_list
