frappe.query_reports["Branches Sales Analysis"] = {
	"filters": [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.year_start(),
			reqd: 1
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1
		},
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1
		},
		{
			fieldname: "range",
			label: __("Range"),
			fieldtype: "Select",
			options: [
				{ "value": "Weekly", "label": __("Weekly") },
				{ "value": "Monthly", "label": __("Monthly") },
				{ "value": "Quarterly", "label": __("Quarterly") },
				{ "value": "Yearly", "label": __("Yearly") }
			],
			default: "Monthly",
			reqd: 1
		}
	],
	after_datatable_render(datatable_obj) {
		const raw_data = frappe.query_report.data;
		if (!raw_data || raw_data.length === 0) return;

		// Extract labels (periods)
		const labels = raw_data.map(row => row.period);

		// Extract branch names from column headers (skip "period" and "real_date")
		const branch_columns = frappe.query_report.columns
			.filter(col => col.fieldname !== "period" && col.fieldname !== "real_date")
			.map(col => ({ label: col.label, key: col.fieldname }));

		const datasets = branch_columns.map(branch => {
			return {
				name: branch.label,
				values: raw_data.map(row => row[branch.key] || 0)
			};
		});

		frappe.query_report.render_chart({
			data: {
				labels,
				datasets
			},
			type: "bar", // bar chart
			height: 300
		});
	}
};
