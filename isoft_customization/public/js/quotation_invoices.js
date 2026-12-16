// Selling Settings "Several Sales Invoices from One Quotation" = Ask for Confirmation:
// before saving a Sales Invoice made from a Quotation that already has another
// invoice, list those invoices (as links) and ask. Prevent mode is enforced on the
// server (quotation_invoices.py); this file only handles the question.
frappe.ui.form.on("Sales Invoice", {
	validate(frm) {
		if (frappe.boot.isoft_quotation_invoices !== "Ask for Confirmation") return;
		if (frm.doc.is_return || frm.doc.docstatus !== 0) return;
		const quotations = Array.from(new Set((frm.doc.items || []).map((d) => d.prevdoc_docname).filter(Boolean)));
		if (!quotations.length) return;

		return frappe.xcall("isoft_customization.quotation_invoices.get_existing_invoices", {
			quotations,
			current: frm.is_new() ? null : frm.doc.name,
		}).then((rows) => {
			if (!rows || !rows.length) return;
			// Asked once per form for the same set of invoices (Save then Submit
			// validates twice).
			const key = rows.map((r) => r.name).sort().join("|");
			if (frm.__isoft_quotation_ok === key) return;

			// frappe.confirm wraps the message in a <p>: inline HTML and <br> only
			// (a nested <p> or <ul> would push the text out of the message box).
			const list = rows.map((r) =>
				`&bull; <a href="/app/sales-invoice/${encodeURIComponent(r.name)}" target="_blank" rel="noopener" style="color: var(--blue-500, #2490ef); text-decoration: underline;">${frappe.utils.escape_html(r.name)}</a>`
				+ ` &mdash; ${frappe.utils.escape_html(r.status)}, ${frappe.utils.escape_html(r.amount)}, `
				+ `${__("Quotation")} <a href="/app/quotation/${encodeURIComponent(r.quotation)}" target="_blank" rel="noopener" style="color: var(--blue-500, #2490ef); text-decoration: underline;">${frappe.utils.escape_html(r.quotation)}</a>`
			).join("<br>");
			const message = `${__("This Quotation already has a Sales Invoice:")}<br>${list}<br><br>`
				+ `<b>${__("Save another invoice for it?")}</b>`;

			return new Promise((resolve) => {
				// frappe.confirm treats closing the dialog (X / Esc) as No.
				const d = frappe.confirm(message, () => {
					frm.__isoft_quotation_ok = key;
					resolve();
				}, () => {
					frappe.validated = false;
					resolve();
				});
				d.set_title(__("Quotation already invoiced"));
				// The v13 router opens /app links in this tab even with target=_blank,
				// which would leave the unsaved invoice: open them in a new tab here.
				d.$wrapper.on("click", "a[target=_blank]", function (e) {
					if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
					e.preventDefault();
					e.stopPropagation();
					window.open(this.href, "_blank", "noopener");
				});
			});
		});
	},
});
