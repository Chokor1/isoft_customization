// First save of a Print Format after opening it stored the original HTML.
//
// Opening a Print Format form runs core print_format.js, which loads the meta of
// its DocType (frappe.model.with_doctype in hide_absolute_value_field). Unless
// that meta was already in the browser, the reply carries every print format of
// the DocType (__print_formats), the open one included, and
// frappe.model.add_to_locals puts each one in `locals` as a NEW object. The form
// kept the old object: edits went into the new one (frappe.model.set_value
// writes to locals), while Save sent the old one, so the first save stored the
// original text and the editor jumped back to it. Saving re-linked the form, so
// later saves worked. Core even notes it: "frm isn't updated in some random cases".
//
// Fix: add_to_locals no longer replaces a top-level document that an open form
// is holding; that form's object stays the one in `locals`. Everything else is
// core's. Normal reloads of the open document go through
// frappe.model.update_in_locals, which updates the object in place, so they are
// not affected.
(function () {
	const model = frappe.model;
	if (!model || !model.add_to_locals || model.add_to_locals.__isoft_open_form_guard) return;
	const core_add_to_locals = model.add_to_locals;

	function held_by_open_form(doc) {
		if (window.cur_frm && window.cur_frm.doc === doc) return true;
		const views = (frappe.views && frappe.views.formview) || {};
		return Object.keys(views).some((key) => {
			const page = views[key];
			return page && page.frm && page.frm.doc === doc;
		});
	}

	model.add_to_locals = function (doc) {
		const existing = doc && doc.doctype && doc.name && !doc.parentfield
			&& locals[doc.doctype] && locals[doc.doctype][doc.name];
		if (existing && existing !== doc && held_by_open_form(existing)) return;
		return core_add_to_locals.apply(this, arguments);
	};
	model.add_to_locals.__isoft_open_form_guard = true;
})();
