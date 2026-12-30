# Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters=None):
    filters = filters or {}

    columns = [
        {"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 200},
        {"label": _("Item Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 250},
        {"label": _("Brand"), "fieldname": "brand", "fieldtype": "Link", "options": "Brand", "width": 150},
        {"label": _("Item Group"), "fieldname": "item_group", "fieldtype": "Link", "options": "Item Group", "width": 200},
    ]

    # Conditionally add columns based on filters
    if filters.get("show_qty_in_print", 1):
        columns.append({"label": _("Available Qty"), "fieldname": "available_qty", "fieldtype": "Float", "width": 120})

    if filters.get("show_price_in_print", 1):
        columns.append({"label": _("Price"), "fieldname": "price", "fieldtype": "Currency", "width": 150})

    if filters.get("show_uom_in_print", 1):
        columns.append({"label": _("Stock UOM"), "fieldname": "stock_uom", "fieldtype": "Link", "options": "UOM", "width": 100})

    columns.append({"label": _("Image"), "fieldname": "image", "fieldtype": "Image", "width": 200})

    conditions = []
    params = {"price_list": filters.get("price_list") or "Standard Selling"}

    if filters.get("brand"):
        conditions.append("item.brand = %(brand)s")
        params["brand"] = filters["brand"]

    if filters.get("item_group"):
        conditions.append("item.item_group = %(item_group)s")
        params["item_group"] = filters["item_group"]

    if filters.get("hide_unavailable_stock"):
        conditions.append("IFNULL(total_qty, 0) > 0")

    if filters.get("hide_zero_price"):
        conditions.append("ip.price_list_rate > 0")

    where_clause = " AND ".join(conditions)
    if where_clause:
        where_clause = "WHERE " + where_clause

    # Available Qty must not pool stock from other companies' warehouses, so the
    # Bin totals are restricted to the warehouses of the selected company (and
    # to a single warehouse when one is picked).
    bin_conditions = []
    if filters.get("company"):
        bin_conditions.append("wh.company = %(company)s")
        params["company"] = filters["company"]

    if filters.get("warehouse"):
        bin_conditions.append("bin.warehouse = %(warehouse)s")
        params["warehouse"] = filters["warehouse"]

    bin_where = " AND ".join(bin_conditions)
    if bin_where:
        bin_where = "WHERE " + bin_where

    query = f"""
    SELECT
        item.name AS item_code,
        item.item_name,
        item.brand,
        item.item_group,
        IFNULL(bin_sum.total_qty, 0) AS available_qty,
        ip.price_list_rate AS price,
        item.stock_uom,
        item.image
    FROM
        `tabItem` item
    LEFT JOIN
        (
            SELECT ip1.item_code, ip1.price_list_rate
            FROM `tabItem Price` ip1
            INNER JOIN (
                SELECT item_code, MAX(creation) AS max_created
                FROM `tabItem Price`
                WHERE selling = 1 AND price_list = %(price_list)s
                GROUP BY item_code
            ) ip2
            ON ip1.item_code = ip2.item_code AND ip1.creation = ip2.max_created
            WHERE ip1.selling = 1 AND ip1.price_list = %(price_list)s
        ) ip
    ON ip.item_code = item.name
    LEFT JOIN
        (
            SELECT bin.item_code, SUM(bin.actual_qty) AS total_qty
            FROM `tabBin` bin
            INNER JOIN `tabWarehouse` wh ON wh.name = bin.warehouse
            {bin_where}
            GROUP BY bin.item_code
        ) bin_sum
    ON bin_sum.item_code = item.name
    {where_clause}
"""

    data = frappe.db.sql(query, params, as_dict=True)

    return columns, data
