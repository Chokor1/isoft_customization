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
			fieldname: "branch",
			label: __("Branch"),
			fieldtype: "Link",
			options: "Branch",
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
			label: __("Article"),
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
			fieldname: "include_returns",
			label: __("Include Returns"),
			fieldtype: "Check",
			default: 0,
		},
	],

	onload(report) {
		report.page.add_inner_button(__("Download Excel"), () => {
			const filters = report.get_filter_values(true);
			if (!filters) return;
			open_url_post(frappe.request.url, {
				cmd: "isoft_customization.isoft_customization.report.manual_discounts_and_price_changes.manual_discounts_and_price_changes.download_excel",
				filters: JSON.stringify(filters),
			});
		});
	},

	formatter(value, row, column, data, default_formatter) {
		// total row: percentages and unit prices do not add up, leave them blank
		if (!data && column.disable_total) return "";
		// a whole-invoice discount row has no item and no quantity
		if (data && column.fieldname === "qty" && !data.item_code) return "";
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		const field = column.fieldname;
		if ((field === "difference_amount" || field === "difference_discount") && flt(data[field]) !== 0) {
			const color = flt(data.difference_amount) < 0 ? "var(--red-600, #c0392b)" : "var(--green-600, #2e7d32)";
			return `<span style="color: ${color}; font-weight: 600">${value}</span>`;
		}
		if (field === "invoiced_rate" && Math.abs(flt(data.invoiced_rate) - flt(data.defined_rate)) > 0.01) {
			return `<span style="color: var(--red-600, #c0392b); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};
