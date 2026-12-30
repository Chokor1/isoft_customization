// Quotation: invoice it directly, and prices that follow the customer.
frappe.ui.form.on("Quotation", {
	refresh(frm) {
		const doc = frm.doc;
		if (doc.docstatus !== 1 || ["Lost", "Ordered"].includes(doc.status)) return;

		const expired = doc.valid_till && frappe.datetime.get_diff(doc.valid_till, frappe.datetime.get_today()) < 0;
		if (expired && !frappe.boot.sysdefaults.allow_sales_order_creation_for_expired_quotation) return;

		frm.add_custom_button(
			__("Sales Invoice"),
			() =>
				frappe.model.open_mapped_doc({
					method: "isoft_customization.quotation_invoices.make_sales_invoice",
					frm: frm,
				}),
			__("Create")
		);
	},
});

// ERPNext only reloads the price list here. This also works out the pricing rules again.
cur_frm.cscript.party_name = function () {
	const frm = this.frm || cur_frm;
	if (frm.doc.quotation_to === "Lead" && frm.doc.party_name) frm.trigger("get_lead_details");
	if (!frm.doc.party_name) return;

	erpnext.utils.get_party_details(
		frm,
		"erpnext.accounts.party.get_party_details",
		{
			posting_date: frm.doc.transaction_date,
			party: frm.doc.party_name,
			party_type: frm.doc.quotation_to === "Lead" ? "Lead" : "Customer",
			price_list: frm.doc.selling_price_list,
		},
		() => frm.cscript.apply_pricing_rule()
	);
};
