# Copyright 2026 Scalizer (<https://www.scalizer.fr>)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

from odoo import models


class MrpConsumptionWarning(models.TransientModel):
    _inherit = "mrp.consumption.warning"

    def action_set_qty(self):
        """Set the consumed quantity of the components to the expected quantity minus the forced quantity."""
        for line in self.mrp_consumption_warning_line_ids:
            forced_qty = line.move_id.qty_consumed_forced
            if forced_qty:
                line.product_expected_qty_uom = max(line.product_expected_qty_uom - forced_qty, 0.0)
        return super().action_set_qty()
