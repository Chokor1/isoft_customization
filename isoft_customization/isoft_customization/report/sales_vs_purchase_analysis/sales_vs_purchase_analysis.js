frappe.query_reports["Sales vs Purchase Analysis"] = {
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
	after_datatable_render: function (datatable_obj) {
		const raw_data = frappe.query_report.data;
		const labels = raw_data.map(row => row.period);
		const sales = raw_data.map(row => row.sales_total);
		const purchase = raw_data.map(row => row.purchase_total);

		const chart_data = {
			labels: labels,
			datasets: [
				{
					name: "Sales",
					values: sales,
					chartType: "line",
					color: "green"
				},
				{
					name: "Purchase",
					values: purchase,
					chartType: "line",
					color: "red"
				}
			]
		};

		const chart_options = {
			data: chart_data,
			type: "line",
			height: 250,
		};

		frappe.query_report.render_chart(chart_options);
		frappe.query_report.raw_chart_data = chart_data;
	},

	get_datatable_options(options) {
		return Object.assign(options, {
			checkboxColumn: false, // you can enable this if needed
		});
	},
};
