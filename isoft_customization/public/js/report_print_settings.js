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

// Pick Columns keeps a report's own print design when its template supports it.
//
// Core query_report.js prints the generic table whenever columns are picked,
// dropping the report's template (General Ledger's "Statement of Accounts").
// A template that carries the marker "isoft:pick-columns" (served by
// overrides/report_print_format.py) is used anyway: the picked fieldnames go to
// it as report.__isoft_picked and as `columns`, and it lays them out in its own
// design. Reports without the marker keep core's behaviour.
(function () {
	const QR = frappe.views && frappe.views.QueryReport && frappe.views.QueryReport.prototype;
	if (!QR || QR.__isoft_pick_columns) return;
	QR.__isoft_pick_columns = true;
	const MARK = "isoft:pick-columns";

	["print_report", "pdf_report"].forEach((method) => {
		const core = QR[method];
		QR[method] = function (print_settings) {
			const format = this.report_settings && this.report_settings.html_format;
			const picked = print_settings && print_settings.columns;
			if (!picked || !picked.length || !format || format.indexOf(MARK) === -1) {
				return core.apply(this, arguments);
			}
			const settings = Object.assign({}, print_settings);
			delete settings.columns; // so core renders the report template, not the generic table
			this.__isoft_picked = picked;
			try {
				return core.call(this, settings);
			} finally {
				this.__isoft_picked = null;
			}
		};
	});

	const core_columns = QR.get_columns_for_print;
	QR.get_columns_for_print = function () {
		const picked = this.__isoft_picked;
		if (picked) {
			return this.get_visible_columns().filter((column) => picked.includes(column.fieldname));
		}
		return core_columns.apply(this, arguments);
	};
})();
