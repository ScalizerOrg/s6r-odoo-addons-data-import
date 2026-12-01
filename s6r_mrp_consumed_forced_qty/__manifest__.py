# Copyright 2026 Scalizer (<https://www.scalizer.fr>)
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
{
    "name": "S6R Manufacturing Order Consumed Forced Qty",
    "version": "20.0.1.0.0",
    "author": "Scalizer",
    "website": "https://www.scalizer.fr",
    "category": "Generic Modules/Scalizer",
    "summary": "Force the quantity of components already consumed outside Odoo on manufacturing orders",
    "sequence": 0,
    "license": "LGPL-3",
    "depends": [
        "mrp",
    ],
    "complexity": "easy",
    "description": """
This module allows to force, on the components of a manufacturing order, a quantity already consumed
outside Odoo (legacy system, other manufacturing order...). The forced quantity is deducted from the
quantity to consume and from the components picking, without stock move, valuation or analytic cost.
It is useful in customer data import scenarios where the work in progress of the legacy system is
taken over.
    """,
    "qweb": [],
    "demo": [],
    "images": [
        "static/description/icon.png",
    ],
    "data": [
        "security/security.xml",
        "views/mrp_production_views.xml",
    ],
    "auto_install": False,
    "installable": True,
    "application": False,
}
