# Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

# import frappe


import frappe

def execute(filters=None):
	filters = frappe._dict(filters)

	group_field = "item_group" if filters.group_by == "Item Group" else "brand"
	metric_field = "qty" if filters.metric == "Qty" else "base_amount"

	columns = [
		{
			"label": filters.group_by,
			"fieldname": "group_value",
			"fieldtype": "Data",
			"width": 200
		},
		{
			"label": filters.metric,
			"fieldname": "value",
			"fieldtype": "Float",
			"width": 120
		}
	]

	data = frappe.db.sql(f"""
		SELECT
			pii.{group_field} AS group_value,
			SUM(pii.{metric_field}) AS value
		FROM
			`tabPurchase Invoice Item` pii
		JOIN
			`tabPurchase Invoice` pi ON pii.parent = pi.name
		WHERE
			pi.docstatus = 1
			AND pi.posting_date BETWEEN %(from_date)s AND %(to_date)s
		GROUP BY
			pii.{group_field}
		ORDER BY
			value DESC
	""", {
		"from_date": filters.from_date,
		"to_date": filters.to_date
	}, as_dict=True)

	chart = {
		"data": {
			"labels": [row["group_value"] for row in data],
			"datasets": [
				{
					"name": filters.metric,
					"values": [row["value"] for row in data]
				}
			]
		},
		"type": "donut"  
	}

	return columns, data, None, chart

