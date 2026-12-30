// Changes a window that ERPNext builds inside one of its own functions.
// `edit(fields)` gets the field list just before the window is made, `made(dialog)` the window.
frappe.provide("isoft_customization");

isoft_customization.with_dialog = function (run, { edit, made }) {
	const Dialog = frappe.ui.Dialog;
	const Edited = function (opts) {
		frappe.ui.Dialog = Dialog; // only the first window
		edit((opts && opts.fields) || []);
		const dialog = new Dialog(opts);
		made && made(dialog);
		return dialog;
	};
	Edited.prototype = Dialog.prototype;
	frappe.ui.Dialog = Edited;
	try {
		return run();
	} finally {
		frappe.ui.Dialog = Dialog;
	}
};
