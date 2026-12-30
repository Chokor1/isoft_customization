// Stock Reconciliation: default warehouse for the rows, barcode scan, and quantities that
// stay as typed when the posting date changes (unless the user ticks the option).
(() => {
	const DOCTYPE = "Stock Reconciliation";
	const KEEP = "update_valuation_and_qty_on_change_posting_date_and_time";

	// ERPNext refetches every row on a date change. Same handler, only when asked for.
	const events = frappe.ui.form.handlers[DOCTYPE] || {};
	events.set_valuation_rate_and_qty_for_all_items = (events.set_valuation_rate_and_qty_for_all_items || []).map(
		(handler) => handler.isoft_optional ? handler : Object.assign(
			(frm, ...rest) => (frm.doc[KEEP] ? handler(frm, ...rest) : undefined), { isoft_optional: true }
		)
	);

	const warehouse_query = (frm) => () => ({
		filters: [
			["Warehouse", "company", "in", ["", cstr(frm.doc.company)]],
			["Warehouse", "is_group", "=", 0],
			["Warehouse", "parent_warehouse", "is", "set"],
		],
	});

	function set_queries(frm) {
		frm.set_query("default_warehouse", warehouse_query(frm));
		if (frm.doc.company) erpnext.queries.setup_queries(frm, "Warehouse", warehouse_query(frm));
	}

	frappe.ui.form.on(DOCTYPE, {
		onload: set_queries,
		company: set_queries,

		default_warehouse(frm) {
			if (!frm.doc.default_warehouse) return;
			(frm.doc.items || []).filter((row) => !row.warehouse).forEach((row) => {
				frappe.model.set_value(row.doctype, row.name, "warehouse", frm.doc.default_warehouse);
			});
			frm.refresh_field("items");
		},

		scan_barcode(frm) {
			new erpnext.TransactionController({ frm }).scan_barcode();
		},
	});

	frappe.ui.form.on("Stock Reconciliation Item", {
		items_add(frm, cdt, cdn) {
			const row = frappe.get_doc(cdt, cdn);
			if (!row.warehouse && frm.doc.default_warehouse) row.warehouse = frm.doc.default_warehouse;
		},

		qty(frm, cdt, cdn) {
			// Nothing left in the warehouse means no serial number either. The server clears it too.
			const row = locals[cdt][cdn];
			if (row.serial_no && flt(row.qty) === 0) frappe.model.set_value(cdt, cdn, "serial_no", "");
		},
	});
})();
