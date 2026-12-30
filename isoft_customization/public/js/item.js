// Create Variant window: every attribute must be filled in. See item_variants.py.
frappe.ui.form.on("Item", {
	setup() {
		const item = window.erpnext && erpnext.item;
		if (!item || !item.show_single_variant_dialog || item.isoft_all_attributes) return;
		item.isoft_all_attributes = true;

		const original = item.show_single_variant_dialog;
		item.show_single_variant_dialog = function (frm) {
			return isoft_customization.with_dialog(() => original.call(this, frm), {
				edit: (fields) => fields.forEach((df) => (df.reqd = 1)),
			});
		};
	},
});
