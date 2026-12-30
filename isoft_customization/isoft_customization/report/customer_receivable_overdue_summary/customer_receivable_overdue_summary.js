// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.query_reports["Customer Receivable Overdue Summary"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_default("company"),
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date",
			"description": __("Optional lower bound. Leave blank for full history up to the To Date."),
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"reqd": 1,
			"default": frappe.datetime.get_today(),
		},
		{
			"fieldname": "account",
			"label": __("Receivable Account"),
			"fieldtype": "Link",
			"options": "Account",
			"get_query": function () {
				const company = frappe.query_report.get_filter_value("company");
				return {
					filters: {
						is_group: 0,
						...(company && { company }),
					},
				};
			},
		},
		{
			"fieldname": "account_like",
			"label": __("Account Starts With"),
			"fieldtype": "Data",
			"default": "311",
			"description": __("Used only when no exact Receivable Account is selected. Blank = all Receivable-type accounts."),
		},
		{
			"fieldname": "party",
			"label": __("Customer"),
			"fieldtype": "Link",
			"options": "Customer",
		},
		{
			"fieldname": "min_balance",
			"label": __("Minimum Absolute Balance"),
			"fieldtype": "Float",
			"default": 1,
			"description": __("Hide rows whose absolute ledger balance is below this value."),
		},
		{
			"fieldname": "only_outstanding",
			"label": __("Only Outstanding > 0"),
			"fieldtype": "Check",
			"default": 1,
			"description": __("Show only rows with positive invoice outstanding."),
		},
	],

	"formatter": function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);

		// Highlight overdue amounts in red.
		if (data && column.fieldname === "overdue" && flt(data.overdue) > 0) {
			value = `<span style="color:var(--red-600,#dc3545);font-weight:600">${value}</span>`;
		}
		return value;
	},
};
