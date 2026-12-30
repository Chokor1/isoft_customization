// "Additional Item Details": a second table with free description lines, each placed after
// an item. The list of items to choose from follows the items of the document.
(function () {
	const doctype = cur_frm.doctype;
	const label = (row) => `${row.item_code} (Row #${row.idx})`;

	function sync(frm) {
		if (!frm.doc.additional_item_details || !frm.fields_dict.items_details) return;

		const items = (frm.doc.items || []).filter((row) => row.item_code).map(label);
		const field = frappe.meta.get_docfield(`${doctype} Additional Item Detail`, "after_item", frm.doc.name);
		if (field) field.options = items.join("\n");

		const lines = frm.doc.items_details || [];
		const valid = lines.filter((line) => items.includes(line.after_item));
		if (valid.length !== lines.length) {
			frm.doc.items_details = valid;
			valid.forEach((line, i) => (line.idx = i + 1));
		}
		frm.refresh_field("items_details");
	}

	frappe.ui.form.on(doctype, { refresh: sync, additional_item_details: sync });
	frappe.ui.form.on(`${doctype} Item`, { items_add: sync });
})();
