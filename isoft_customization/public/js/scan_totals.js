// Total Lines and Total Quantity beside the Scan Barcode box, live while scanning.
// See scan_totals.py for the fields. Where the document has ERPNext's own total_qty the
// same control is moved up here (v13 cannot reorder standard fields), so there is still
// one Total Quantity on the form. Documents without a scan box (Quotation, Supplier
// Quotation, Request for Quotation), or with it switched off in Stock Settings, show the
// totals just above the items table.
(function () {
	const FORMS = {
		"Quotation": "Quotation Item",
		"Sales Order": "Sales Order Item",
		"Delivery Note": "Delivery Note Item",
		"Sales Invoice": "Sales Invoice Item",
		"POS Invoice": "POS Invoice Item",
		"Sales POS Invoice": "Sales Invoice Item",
		"Request for Quotation": "Request for Quotation Item",
		"Supplier Quotation": "Supplier Quotation Item",
		"Purchase Order": "Purchase Order Item",
		"Purchase Receipt": "Purchase Receipt Item",
		"Purchase Invoice": "Purchase Invoice Item",
		"Material Request": "Material Request Item",
		"Stock Entry": "Stock Entry Detail",
		"Stock Reconciliation": "Stock Reconciliation Item",
	};
	const LINES = "isoft_total_lines";

	function qty_field(frm) {
		return frm.fields_dict.total_qty || frm.fields_dict.isoft_total_qty;
	}

	function build(frm) {
		const { scan_barcode: scan, items, [LINES]: lines } = frm.fields_dict;
		if (frm.__isoft_scan_totals || !lines || !items || !items.grid) return;
		frm.__isoft_scan_totals = true;

		const $row = $('<div class="isoft-scan-row"></div>').insertBefore((scan || items).$wrapper);
		if (scan) $row.append(scan.$wrapper);
		[lines, qty_field(frm)].forEach((f) => f && $row.append(f.$wrapper.addClass("isoft-scan-total")));

		// Every way rows come and go (scan, Get Items From, delete, upload) ends in a
		// refresh of the grid.
		const refresh = items.grid.refresh;
		items.grid.refresh = function () {
			const out = refresh.apply(this, arguments);
			update(frm);
			return out;
		};
	}

	function show(frm, field, value) {
		if (!field || frm.doc[field.df.fieldname] === value) return;
		// Set directly: a display total must not mark the document as edited.
		frm.doc[field.df.fieldname] = value;
		field.refresh();
	}

	function update(frm) {
		if (!frm.__isoft_scan_totals || !frm.doc) return;
		// A new document starts with one empty row, which is not a line yet.
		const rows = (frm.doc.items || []).filter((d) => d.item_code || d.item_name);
		show(frm, frm.fields_dict[LINES], rows.length);

		const qty = qty_field(frm);
		// Once submitted, ERPNext's own total stays as stored.
		if (!qty || (qty.df.fieldname === "total_qty" && frm.doc.docstatus !== 0)) return;
		show(frm, qty, flt(rows.reduce((sum, d) => sum + flt(d.qty), 0), precision(qty.df.fieldname, frm.doc)));
	}

	Object.keys(FORMS).forEach((doctype) => {
		frappe.ui.form.on(doctype, {
			refresh(frm) {
				build(frm);
				update(frm);
			},
		});
	});
	Array.from(new Set(Object.values(FORMS))).forEach((child) => {
		frappe.ui.form.on(child, { qty: update, item_code: update });
	});
})();
