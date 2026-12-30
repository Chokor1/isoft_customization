// Copyright (c) 2025, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt
/* eslint-disable */

/* eslint-disable */

frappe.query_reports["Sales Catalog"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 1
		},
		{
			"fieldname": "warehouse",
			"label": __("Warehouse"),
			"fieldtype": "Link",
			"options": "Warehouse",
			"get_query": function () {
				return {
					filters: {
						company: frappe.query_report.get_filter_value("company"),
						is_group: 0
					}
				};
			}
		},
		{
			"fieldname": "price_list",
			"label": __("Price List"),
			"fieldtype": "Link",
			"options": "Price List",
			"default": "Standard Selling",
			"get_query": function () {
				return { filters: { selling: 1 } };
			}
		},
		{
			"fieldname": "brand",
			"label": "Brand",
			"fieldtype": "Link",
			"options": "Brand",
			"default": "",
			"reqd": 0
		},
		{
			"fieldname": "item_group",
			"label": "Item Group",
			"fieldtype": "Link",
			"options": "Item Group",
			"default": "",
			"reqd": 0
		},
		{
			"fieldname": "hide_unavailable_stock",
			"label": "Hide Unavailable Stock",
			"fieldtype": "Check",
			"default": 1
		},
		{
			"fieldname": "hide_zero_price",
			"label": "Hide Zero Price",
			"fieldtype": "Check",
			"default": 1
		},
		{
			"fieldname": "show_brand_in_print",
			"label": "Show Brand In Print",
			"fieldtype": "Check",
			"default": 1
		},
		{
			"fieldname": "show_item_group_in_print",
			"label": "Show Item Group In Print",
			"fieldtype": "Check",
			"default": 1
		},
	{
		"fieldname": "show_uom_in_print",
		"label": "Show UOM In Print",
		"fieldtype": "Check",
		"default": 1
	},
	{
		"fieldname": "show_qty_in_print",
		"label": "Show Qty In Print",
		"fieldtype": "Check",
		"default": 1
	},
	{
		"fieldname": "show_price_in_print",
		"label": "Show Price In Print",
		"fieldtype": "Check",
		"default": 1
	}
	]
};
