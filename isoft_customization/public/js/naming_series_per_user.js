// Client-side enforcement of Naming Series Per User
// Filters naming_series dropdown options based on user assignments loaded at boot

frappe.provide("erpnext.naming_series_per_user");

$(document).on("app_ready", function () {
	if (!frappe.boot.naming_series_per_user || frappe.session.user === "Administrator") {
		return;
	}

	erpnext.naming_series_per_user.assignments = frappe.boot.naming_series_per_user;

	// Patch frappe.ui.form.Form.prototype.refresh to intercept all form refreshes
	const original_refresh = frappe.ui.form.Form.prototype.refresh;
	frappe.ui.form.Form.prototype.refresh = function (...args) {
		const result = original_refresh.apply(this, args);
		erpnext.naming_series_per_user.apply_filter(this);
		return result;
	};
});

// Doctypes already wired to re-filter when their Company changes.
erpnext.naming_series_per_user.watched_doctypes = {};

/*	The allowed series depend on the document's company, so the dropdown has to
	be rebuilt when the user switches company on a new document. Form.refresh
	does not fire on a field change, so register a model event once per doctype.
*/
erpnext.naming_series_per_user.watch_company = function (frm) {
	if (erpnext.naming_series_per_user.watched_doctypes[frm.doctype]) return;
	erpnext.naming_series_per_user.watched_doctypes[frm.doctype] = true;

	frappe.model.on(frm.doctype, "company", function (fieldname, value, doc) {
		if (cur_frm && cur_frm.doc && cur_frm.doc.name === doc.name) {
			erpnext.naming_series_per_user.apply_filter(cur_frm);
		}
	});
};

erpnext.naming_series_per_user.apply_filter = function (frm) {
	const assignments = erpnext.naming_series_per_user.assignments;
	if (!assignments) return;

	// {company: [series, ...]}, with "" as the fallback for companies that have
	// no assignment of their own. A company-specific list wins over it.
	const by_company = assignments[frm.doctype];
	if (!by_company) return;

	erpnext.naming_series_per_user.watch_company(frm);

	const allowed_series = by_company[frm.doc.company] || by_company[""];
	if (!allowed_series || !allowed_series.length) return;

	const naming_series_field = frm.fields_dict.naming_series;
	if (!naming_series_field) return;

	const options_str = allowed_series.join("\n");

	// Update both the meta and the field widget
	frm.set_df_property("naming_series", "options", options_str);

	// If current value is not in allowed list, set to first allowed
	if (frm.doc.__islocal && !allowed_series.includes(frm.doc.naming_series)) {
		frm.set_value("naming_series", allowed_series[0]);
	}

	frm.refresh_field("naming_series");
};
