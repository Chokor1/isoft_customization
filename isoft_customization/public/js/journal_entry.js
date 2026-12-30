// Journal Entry rows, as our accountants work with them:
// - a new row takes the currency and exchange rate of the last one, not its party,
//   and balances the entry in the row's own currency;
// - changing the posting date does not fetch new rates over the ones typed.

(() => {
	// ERPNext's own handler on this event does nothing except fetch the rates again.
	const handlers = (frappe.ui.form.handlers["Journal Entry"] || {}).posting_date;
	if (handlers) {
		frappe.ui.form.handlers["Journal Entry"].posting_date = handlers.filter(
			(handler) => !String(handler).includes("erpnext.journal_entry.set_exchange_rate")
		);
	}
})();

frappe.ui.form.on("Journal Entry", {
	setup(frm) {
		frm.cscript.accounts_add = isoft_add_journal_row;
	},
	onload(frm) {
		frm.cscript.accounts_add = isoft_add_journal_row;
	},
});

function isoft_add_journal_row(doc, cdt, cdn) {
	const row = frappe.get_doc(cdt, cdn);
	let difference = 0;

	(doc.accounts || []).forEach((d) => {
		if (d.name === row.name) return;
		if (d.account_currency && d.exchange_rate) {
			row.account_currency = d.account_currency;
			row.exchange_rate = d.exchange_rate;
		}
		difference += flt(d.debit) - flt(d.credit);
	});

	difference = flt(difference, precision("debit", row));
	const in_row_currency = flt(Math.abs(difference) / (flt(row.exchange_rate) || 1), precision("debit_in_account_currency", row));
	if (difference > 0) {
		row.credit_in_account_currency = in_row_currency;
		row.credit = difference;
	} else if (difference < 0) {
		row.debit_in_account_currency = in_row_currency;
		row.debit = -difference;
	}
	cur_frm.cscript.update_totals(doc);
}
