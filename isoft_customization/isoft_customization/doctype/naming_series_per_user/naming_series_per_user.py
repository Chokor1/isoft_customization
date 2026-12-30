# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class NamingSeriesPerUser(Document):
	def validate(self):
		self.validate_doctype_has_naming_series()
		self.validate_naming_series_options()
		self.validate_duplicate_series()
		self.validate_unique_assignment()

	def validate_doctype_has_naming_series(self):
		meta = frappe.get_meta(self.reference_doctype)
		if not meta.get_field("naming_series"):
			frappe.throw(
				_("Document Type {0} does not have a Naming Series field").format(self.reference_doctype)
			)

	def validate_naming_series_options(self):
		valid_options = get_naming_series_options(self.reference_doctype)
		if not valid_options:
			return

		for row in self.naming_series:
			if row.naming_series not in valid_options:
				frappe.throw(
					_("Row {0}: Naming Series {1} is not a valid option for {2}. Valid options: {3}").format(
						row.idx, row.naming_series, self.reference_doctype, ", ".join(valid_options)
					)
				)

	def validate_duplicate_series(self):
		series_list = [row.naming_series for row in self.naming_series]
		duplicates = set([s for s in series_list if series_list.count(s) > 1])
		if duplicates:
			frappe.throw(_("Duplicate Naming Series: {0}").format(", ".join(duplicates)))

	def validate_unique_assignment(self):
		"""One assignment per (doctype, user, company).

		A blank company is the fallback used by every company that has no
		assignment of its own, so it may coexist with company-specific rows.
		"""
		siblings = frappe.get_all(
			"Naming Series Per User",
			filters={
				"reference_doctype": self.reference_doctype,
				"user": self.user,
				"name": ("!=", self.name),
			},
			fields=["name", "company"],
		)
		existing = next(
			(row.name for row in siblings if (row.company or "") == (self.company or "")), None
		)
		if existing:
			frappe.throw(
				_("An assignment already exists for {0}, {1} and company {2}: {3}").format(
					self.reference_doctype,
					self.user,
					self.company or _("(all companies)"),
					existing,
				)
			)


def get_naming_series_options(doctype):
	meta = frappe.get_meta(doctype)
	naming_series_field = meta.get_field("naming_series")
	if not naming_series_field or not naming_series_field.options:
		return []
	return [s.strip() for s in naming_series_field.options.split("\n") if s.strip()]


@frappe.whitelist()
def get_naming_series_for_doctype(doctype):
	"""Get naming series options for a given doctype."""
	frappe.has_permission(doctype, throw=True)
	return get_naming_series_options(doctype)


def get_assignment(doctype, user, company=None):
	"""Resolve the assignment that governs `user` on `doctype` in `company`.

	A company-specific assignment wins; otherwise the company-agnostic one
	(blank company) applies. Returns None when the user is unrestricted here.
	"""
	candidates = frappe.get_all(
		"Naming Series Per User",
		filters={"reference_doctype": doctype, "user": user, "enabled": 1},
		fields=["name", "company"],
	)

	# Filtered here rather than in SQL so that rows predating the company field
	# (stored as NULL) are still read as the company-agnostic fallback.
	candidates = [row for row in candidates if not row.company or row.company == company]
	if not candidates:
		return None

	# Prefer the company-specific row over the blank fallback.
	candidates.sort(key=lambda row: 0 if row.company else 1)
	return candidates[0].name


@frappe.whitelist()
def get_allowed_naming_series(doctype, user=None, company=None):
	"""Get allowed naming series for a user and doctype within a company.

	If no assignment applies, all series are available.
	If one applies, only its assigned series are available.
	"""
	if not user:
		user = frappe.session.user

	if user == "Administrator":
		return get_naming_series_options(doctype)

	assignment = get_assignment(doctype, user, company)

	if not assignment:
		return get_naming_series_options(doctype)

	doc = frappe.get_doc("Naming Series Per User", assignment)
	return [row.naming_series for row in doc.naming_series]


@frappe.whitelist()
def get_doctypes_with_naming_series():
	"""Return list of doctypes that have naming_series field."""
	doctypes = list(
		set(
			frappe.db.sql_list(
				"SELECT parent FROM `tabDocField` WHERE fieldname='naming_series'"
			)
			+ frappe.db.sql_list(
				"SELECT dt FROM `tabCustom Field` WHERE fieldname='naming_series'"
			)
		)
	)
	return sorted(doctypes)


def validate_naming_series_for_user(doc, method=None):
	"""Server-side validation: ensure user can only use allowed naming series.

	If the user has no Naming Series Per User assignment for this doctype,
	they are unrestricted and may use any naming series.
	"""
	if not doc.get("naming_series") or frappe.session.user == "Administrator":
		return

	if doc.flags.ignore_naming_series_validation:
		return

	# Skip validation for POS transactions where naming series is set by the POS Profile
	if doc.get("pos_profile"):
		return

	# If the user has no assignment for this doctype in this company, they are
	# unrestricted. This allows e.g. POS-driven Journal Entry / Payment Entry
	# creation to use custom naming series defined on the POS Profile.
	assignment = get_assignment(doc.doctype, frappe.session.user, doc.get("company"))
	if not assignment:
		return

	allowed_doc = frappe.get_doc("Naming Series Per User", assignment)
	allowed = [row.naming_series for row in allowed_doc.naming_series]
	if doc.naming_series not in allowed:
		frappe.throw(
			_("You are not allowed to use the naming series {0} for {1}").format(
				doc.naming_series, doc.doctype
			)
		)


def boot_session(bootinfo):
	"""The user's own series: {doctype: {company: [series, ...]}}, "" = any other company."""
	user = frappe.session.user
	if user in ("Administrator", "Guest"):
		return

	result = {}
	for assignment in frappe.get_all(
		"Naming Series Per User",
		filters={"user": user, "enabled": 1},
		fields=["name", "reference_doctype", "company"],
	):
		series = frappe.get_all(
			"Naming Series Per User Detail",
			filters={"parent": assignment.name, "parenttype": "Naming Series Per User"},
			order_by="idx",
			pluck="naming_series",
		)
		if series:
			result.setdefault(assignment.reference_doctype, {})[assignment.company or ""] = series

	if result:
		bootinfo.naming_series_per_user = result
