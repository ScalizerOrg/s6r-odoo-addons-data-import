# Copyright 2026 Scalizer (<https://www.scalizer.fr>)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import api, fields, models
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
    qty_original = fields.Float(
        string="Original Qty",
        help="Full quantity of the component: forced consumed quantity plus quantity to consume.",
        digits="Product Unit",
        compute="_compute_qty_with_forced",
    )

    qty_consumed_total = fields.Float(
        string="Total Consumed Qty",
        help="Quantity consumed in Odoo plus forced consumed quantity.",
        digits="Product Unit",
        compute="_compute_qty_with_forced",
    )

    @api.depends("product_uom_qty", "quantity", "qty_consumed_forced")
    def _compute_qty_with_forced(self):
        """Add the forced consumed quantity to the quantity to consume and to the consumed quantity."""
        for move in self:
            move.qty_original = move.product_uom_qty + move.qty_consumed_forced
            move.qty_consumed_total = move.quantity + move.qty_consumed_forced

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

    @api.model_create_multi
    def create(self, vals_list):
        """Deduct the forced consumed quantity from the full quantity of the new component.

        On creation, ``product_uom_qty`` is the full quantity of the component (BoM line,
        import...), the quantity to consume is this quantity minus the forced quantity.
        """
        for vals in vals_list:
            if vals.get("qty_consumed_forced") and "product_uom_qty" in vals:
                vals["product_uom_qty"] = vals["product_uom_qty"] - vals["qty_consumed_forced"]
        moves = super().create(vals_list)
        for move in moves:
            if move.qty_consumed_forced:
                move._check_qty_consumed_forced(move.qty_consumed_forced, move.product_uom_qty)
        return moves

    def write(self, vals):
        """Deduct the change of forced consumed quantity from the quantity to consume.

        The quantity to consume of each move is decreased (or increased) by the change of the
        forced consumed quantity, unless a different quantity to consume is written with it
        (the web client always sends the unchanged quantity to consume, ``force_save``). On a
        confirmed manufacturing order, the standard ``write`` of ``mrp`` then updates the
        pending components picking.
        """
        if "qty_consumed_forced" not in vals:
            return super().write(vals)
        new_forced = vals["qty_consumed_forced"] or 0.0
        for move in self:
            move_vals = dict(vals)
            if move.uom_id.compare(new_forced, move.qty_consumed_forced) == 0:
                super(StockMove, move).write(move_vals)
                continue
            demand = move_vals.get("product_uom_qty")
            if demand is None or move.uom_id.compare(demand, move.product_uom_qty) == 0:
                demand = move.product_uom_qty + move.qty_consumed_forced - new_forced
                move_vals["product_uom_qty"] = demand
            move._check_qty_consumed_forced(new_forced, demand)
            super(StockMove, move).write(move_vals)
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
