// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on("Naming Series Per User", {
	onload(frm) {
		/*	A blank Company means "restrict this user in every company", which is
			how every assignment behaved before Company existed. Frappe prefills
			any Link field named `company` with the creator's default company, so
			a new assignment would silently be scoped to one company and leave the
			user unrestricted in all the others. Clear it so blank stays the
			default and scoping a row to a company is a deliberate choice.
			(The `no_default` docfield property that would do this declaratively
			only exists in Frappe v14+.)
		*/
		if (frm.is_new() && !frm.doc.__company_default_cleared) {
			frm.doc.__company_default_cleared = true;
			frm.set_value("company", null);
		}
	},

	setup(frm) {
		// Filter reference_doctype to only show doctypes with naming_series
		frm.set_query("reference_doctype", function () {
			return {
				filters: {
					name: ["in", frm.__doctypes_with_naming_series || []],
				},
			};
		});

		frm.set_query("user", function () {
			return {
				filters: {
					enabled: 1,
					user_type: "System User",
				},
			};
		});

		// Load doctypes with naming_series
		frappe.call({
			method: "isoft_customization.isoft_customization.doctype.naming_series_per_user.naming_series_per_user.get_doctypes_with_naming_series",
			callback(r) {
				if (r.message) {
					frm.__doctypes_with_naming_series = r.message;
				}
			},
		});
	},

	refresh(frm) {
		frm.fields_dict.naming_series.grid.update_docfield_property(
			"naming_series",
			"fieldtype",
			"Select"
		);

		if (frm.doc.reference_doctype) {
			frm.events.load_series_options(frm);
		}

		if (!frm.is_new()) {
			frm.add_custom_button(__("View Assignments for this DocType"), function () {
				frappe.set_route("List", "Naming Series Per User", {
					reference_doctype: frm.doc.reference_doctype,
				});
			});
		}
	},

	reference_doctype(frm) {
		// Clear existing naming series rows when doctype changes
		frm.doc.naming_series = [];
		frm.refresh_field("naming_series");
		if (frm.doc.reference_doctype) {
			frm.events.load_series_options(frm);
		}
	},

	load_series_options(frm) {
		frappe.call({
			method: "isoft_customization.isoft_customization.doctype.naming_series_per_user.naming_series_per_user.get_naming_series_for_doctype",
			args: { doctype: frm.doc.reference_doctype },
			callback(r) {
				if (r.message) {
					const options = [""].concat(r.message);
					frm.fields_dict.naming_series.grid.update_docfield_property(
						"naming_series",
						"options",
						options.join("\n")
					);
					frm.fields_dict.naming_series.grid.update_docfield_property(
						"naming_series",
						"fieldtype",
						"Select"
					);
					frm.refresh_field("naming_series");
				}
			},
		});
	},
});
