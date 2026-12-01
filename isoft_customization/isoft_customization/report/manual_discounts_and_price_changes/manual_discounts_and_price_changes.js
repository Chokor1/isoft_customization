// Copyright (c) 2026, Isoft and contributors
// For license information, please see license.txt

frappe.query_reports["Manual Discounts and Price Changes"] = {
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
			fieldname: "channel",
			label: __("POS / Not POS"),
			fieldtype: "Select",
			options: [
				{ value: "All", label: __("All") },
				{ value: "POS", label: __("POS") },
				{ value: "Desk", label: __("Not POS") },
			],
			default: "All",
		},
		{
			fieldname: "change_type",
			label: __("Change"),
			fieldtype: "Select",
			options: [
				{ value: "All", label: __("All") },
				{ value: "Discounts", label: __("Discounts") },
				{ value: "List price changes", label: __("List price changes") },
				{ value: "Price above list", label: __("Price above list") },
				{ value: "Invoice discounts", label: __("Invoice discounts") },
			],
			default: "All",
		},
		{
			fieldname: "user",
			label: __("User"),
			fieldtype: "Link",
			options: "User",
			get_query: () => ({ filters: { user_type: "System User" } }),
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
		},
		{
			fieldname: "pos_profile",
			label: __("POS Profile"),
			fieldtype: "Link",
			options: "POS Profile",
		},
		{
			fieldname: "min_discount",
			label: __("Min Discount %"),
			fieldtype: "Float",
		},
		{
			fieldname: "group_by",
			label: __("Summary By"),
			fieldtype: "Select",
			options: [
				{ value: "", label: __("No summary (every line)") },
				{ value: "User", label: __("User") },
				{ value: "Customer", label: __("Customer") },
				{ value: "Item", label: __("Item") },
				{ value: "Invoice", label: __("Invoice") },
				{ value: "Change", label: __("Change") },
			],
			default: "",
		},
		{
			fieldname: "include_pricing_rules",
			label: __("Include Pricing Rule Discounts"),
			fieldtype: "Check",
			default: 0,
		},
		{
			fieldname: "include_returns",
			label: __("Include Returns"),
			fieldtype: "Check",
			default: 0,
		},
	],

	formatter(value, row, column, data, default_formatter) {
		// total row: averages and unit prices do not add up, leave them blank
		if (!data && column.disable_total) return "";
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		const red = (v) => `<span style="color: var(--red-600, #c0392b); font-weight: 600">${v}</span>`;
		const amber = (v) => `<span style="color: var(--orange-600, #b9600b); font-weight: 600">${v}</span>`;
		if (column.fieldname === "change" && data.change) {
			if (/lowered|typed|baixad|digitad/i.test(data.change)) return red(value);
			return amber(value);
		}
		if (column.fieldname === "list_price" && data.catalogue_price != null
				&& Math.abs(flt(data.list_price) - flt(data.catalogue_price)) > 0.01) {
			return red(value);
		}
		if ((column.fieldname === "discount_percent" || column.fieldname === "max_discount")
				&& flt(data[column.fieldname]) >= 30) {
			return red(value);
		}
		return value;
	},
};
