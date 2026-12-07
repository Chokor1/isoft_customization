// Copyright (c) 2026, Isoft and contributors
// For license information, please see license.txt

frappe.query_reports["Items Not Reconciled"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
			on_change() {
				frappe.query_report.set_filter_value("warehouse", "");
			},
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
			get_query: () => ({
				filters: { company: frappe.query_report.get_filter_value("company") },
			}),
		},
		{
			fieldname: "item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group",
		},
		{
			fieldname: "brand",
			label: __("Brand"),
			fieldtype: "Link",
			options: "Brand",
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
			get_query: () => ({ filters: { is_stock_item: 1, has_variants: 0 } }),
		},
		{
			fieldname: "based_on",
			label: __("Based On"),
			fieldtype: "Select",
			options: [
				{ value: "Item and Warehouse", label: __("Item and Warehouse") },
				{ value: "Item", label: __("Item") },
			],
			default: "Item and Warehouse",
		},
		{
			fieldname: "show",
			label: __("Show"),
			fieldtype: "Select",
			options: [
				{ value: "Items With Stock", label: __("Items With Stock") },
				{ value: "All Stock Items", label: __("All Stock Items") },
			],
			default: "Items With Stock",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		if (data && column.fieldname === "last_reconciliation_date" && !data.last_reconciliation_date) {
			return `<span style="color: var(--red-600, #c0392b); font-weight: 600">${__("Never")}</span>`;
		}
		return default_formatter(value, row, column, data);
	},
};
