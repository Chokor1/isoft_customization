// Report Print / PDF: the dialog's choices stayed for the rest of the page session.
//
// Core frappe.ui.get_print_settings (form/print_utils.js) does
// `$.extend(locals[":Print Settings"]["Print Settings"], dialog values)`, so it
// writes every choice into the browser's one shared Print Settings object. An
// unticked "Pick Columns" sends no `columns` value at all (empty values are
// skipped), so a column list picked once was never cleared. query_report.js
// prints the generic table whenever `columns` is set, so after one
// Pick Columns every later print or PDF of any report (General Ledger's
// "Statement of Accounts" included) came out as the plain table until a
// browser refresh.
//
// Fix: keep core's dialog, but give the caller its own copy of the values, put
// the shared object back as it was, and drop `columns` unless Pick Columns is
// ticked on this print.
(function () {
	if (!frappe.ui.get_print_settings || frappe.ui.get_print_settings.__isoft_no_sticky) return;
	const core_get_print_settings = frappe.ui.get_print_settings;

	frappe.ui.get_print_settings = function (pdf, callback, letter_head, pick_columns) {
		const shared = locals[":Print Settings"] && locals[":Print Settings"]["Print Settings"];
		const before = shared ? Object.assign({}, shared) : null;

		return core_get_print_settings.call(this, pdf, function (data) {
			const settings = Object.assign({}, data);
			if (shared && before) {
				Object.keys(shared).forEach((key) => delete shared[key]);
				Object.assign(shared, before);
			}
			if (!settings.pick_columns) delete settings.columns;
			return callback(settings);
		}, letter_head, pick_columns);
	};
	frappe.ui.get_print_settings.__isoft_no_sticky = true;
})();
