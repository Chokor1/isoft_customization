// "Rebuild Ledger" on a submitted Sales Invoice that has no ledger entries.
// System Managers only; the server checks again. See ledger_repair.py.
frappe.ui.form.on("Sales Invoice", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1 || !frappe.user.has_role("System Manager")) return;
		const name = frm.doc.name;
		const method = "isoft_customization.ledger_repair.";

		frappe.xcall(method + "get_missing", { name }).then((missing) => {
			if (!missing || !(missing.stock || missing.accounts) || frm.doc.name !== name) return;

			frm.add_custom_button(__("Rebuild Ledger"), () => {
				frappe.confirm(__("{0} has no ledger entries. Post them now?", [name]), () => {
					frappe.xcall(method + "rebuild", { name }).then(() => {
						frappe.show_alert({ message: __("Ledger entries posted"), indicator: "green" });
						frm.reload_doc();
					});
				});
			});
		});
	},
});
