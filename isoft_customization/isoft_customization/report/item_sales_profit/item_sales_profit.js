// Copyright (c) 2026, Isoft and contributors
// For license information, please see license.txt

frappe.query_reports["Item Sales Profit"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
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
			fieldname: "item_group",
			label: __("Category"),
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
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "include_returns",
			label: __("Include Credit Notes"),
			fieldtype: "Check",
			default: 1,
		},
	],

	formatter(value, row, column, data, default_formatter) {
		// The total row: per-unit columns and margin mean nothing summed.
		if (data && !data.invoice && column.disable_total) return "";
		value = default_formatter(value, row, column, data);
		if (data && (column.fieldname === "profit" || column.fieldname === "margin") && data[column.fieldname] < 0) {
			value = `<span style="color: var(--red-500, #e24c4c)">${value}</span>`;
		}
		return value;
	},
};
