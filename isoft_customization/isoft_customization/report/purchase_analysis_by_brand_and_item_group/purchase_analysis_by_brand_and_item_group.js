// Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Purchase Analysis by Brand and Item Group"] = {
	"filters": [
		{
			"fieldname": "group_by",
			"label": "Group By",
			"fieldtype": "Select",
			"options": ["Item Group", "Brand"],
			"default": "Item Group",
			"reqd": 1
		},
		{
			"fieldname": "metric",
			"label": "Metric",
			"fieldtype": "Select",
			"options": ["Qty", "Amount"],
			"default": "Amount",
			"reqd": 1
		},
		{
			"fieldname": "from_date",
			"label": "From Date",
			"fieldtype": "Date",
			"default": frappe.datetime.add_months(frappe.datetime.get_today(), -1),
			"reqd": 1
		},
		{
			"fieldname": "to_date",
			"label": "To Date",
			"fieldtype": "Date",
			"default": frappe.datetime.get_today(),
			"reqd": 1
		}
	]
};
