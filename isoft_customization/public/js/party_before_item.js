// Quotation: pick the customer (or lead) before the items, as other sales documents ask.
// Without it the item prices would be loaded for nobody.
$(document).on("app_ready", function () {
	const proto = window.erpnext && erpnext.TransactionController && erpnext.TransactionController.prototype;
	if (!proto || !proto.validate_company_and_party || proto._isoft_party_before_item) return;
	proto._isoft_party_before_item = true;

	const original = proto.validate_company_and_party;
	proto.validate_company_and_party = function () {
		const valid = original.apply(this, arguments);
		const doc = this.frm.doc;
		if (
			valid &&
			!frappe.flags.ignore_company_party_validation &&
			frappe.meta.has_field(doc.doctype, "party_name") &&
			!doc.party_name
		) {
			frappe.msgprint(
				__("Please specify") + ": " + __(frappe.meta.get_label(doc.doctype, "party_name", doc.name)) +
					". " + __("It is needed to fetch Item Details.")
			);
			return false;
		}
		return valid;
	};
});
