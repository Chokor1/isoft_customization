// Landed costs may also be booked on a Payable account (freight still owed, for example).
["Landed Cost Voucher", "Stock Entry"].forEach((doctype) => {
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			const table = doctype === "Landed Cost Voucher" ? "taxes" : "additional_costs";
			frm.set_query("expense_account", table, () => ({
				filters: {
					account_type: ["in", ["Tax", "Chargeable", "Income Account", "Expenses Included In Valuation",
						"Expenses Included In Asset Valuation", "Payable"]],
					company: frm.doc.company,
				},
			}));
		},
	});
});
