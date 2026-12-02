# Copyright 2026 Scalizer (<https://www.scalizer.fr>)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    def _compute_move_raw_ids(self):
        """Keep the forced consumed quantity deducted when a draft order is recomputed from its BoM."""
        res = super()._compute_move_raw_ids()
        if self.env.context.get("skip_compute_move_raw_ids"):
            return res
        for production in self:
            if production.state != "draft" or not (
                production.bom_id and production.product_id and production.product_qty > 0
            ):
                continue
            for move in production.move_raw_ids:
                if move.bom_line_id and move.qty_consumed_forced:
                    move.product_uom_qty = max(move.product_uom_qty - move.qty_consumed_forced, 0.0)
        return res

    def _update_raw_moves(self, factor):
        """Apply the change of quantity to produce to the full quantity of the components.

        :param float factor: ratio between the new and the old quantity to produce
        :return: list of tuples (move, old quantity, new quantity)
        :rtype: list
        """
        forced_moves = self.move_raw_ids.filtered(
            lambda m: m.qty_consumed_forced and m.state not in ("done", "cancel")
        )
        old_qties = {move.id: move.product_uom_qty for move in forced_moves}
        update_info = [info for info in super()._update_raw_moves(factor) if info[0] not in forced_moves]
        for move in forced_moves:
            old_qty = old_qties[move.id]
            total_qty = move.uom_id.round((old_qty + move.qty_consumed_forced) * factor, rounding_method="UP")
            new_qty = max(total_qty - move.qty_consumed_forced, 0.0)
            if move.uom_id.compare(new_qty, move.product_uom_qty):
                move.write({"product_uom_qty": new_qty})
            update_info.append((move, old_qty, new_qty))
        return update_info

    def _get_consumption_issues(self):
        """Add the forced consumed quantity to the consumed quantity of each component.

        :return: list of tuples (mo, product, uom, move [opt], consumed_qty, expected_qty)
        :rtype: list
        """
        issues = super()._get_consumption_issues()
        if self.env.context.get("skip_consumption", False):
            return issues
        result = []
        checked_moves = set()
        for order, product, uom, move, consumed_qty, expected_qty in issues:
            if move and move.qty_consumed_forced:
                checked_moves.add(move.id)
                consumed_qty += move.qty_consumed_forced
                if uom.compare(consumed_qty, expected_qty) == 0:
                    continue
            result.append((order, product, uom, move, consumed_qty, expected_qty))
        # A move without issue in the standard check has picked exactly the expected quantity:
        # with its forced quantity, it is over-consumed.
        for order in self:
            for move in order.move_raw_ids:
                if not move.qty_consumed_forced or move.id in checked_moves or move.state == "cancel":
                    continue
                picked_qty = sum(
                    ml.uom_id._compute_quantity(ml.quantity, move.uom_id, round=False)
                    for ml in move.move_line_ids
                    if ml.picked or not move._should_bypass_set_qty_producing()
                )
                result.append(
                    (order, move.product_id, move.uom_id, move, picked_qty + move.qty_consumed_forced, picked_qty)
                )
        return result

    def copy_data(self, default=None):
        """Also copy the components entirely consumed outside Odoo, dropped by the standard copy.

        :param dict default: default values of the copy
        :return: list of values of the copies
        :rtype: list
        """
        vals_list = super().copy_data(default=default)
        if default and "move_raw_ids" in default:
            return vals_list
        for production, vals in zip(self, vals_list, strict=True):
            forced_moves = production.move_raw_ids.filtered(
                lambda m: m.qty_consumed_forced and m.state != "cancel" and m.product_qty == 0.0
            )
            if forced_moves:
                vals.setdefault("move_raw_ids", [])
                vals["move_raw_ids"] += [(0, 0, move_vals) for move_vals in forced_moves.copy_data()]
        return vals_list
