"""Fields that used to be edits inside frappe / erpnext and are Custom Fields now.

The database columns never went away, so a field created here shows the old data again.
A field core still has is skipped: this app may reach a server before the clean core
does, and the next migrate after that creates it.

Runs from after_migrate; idempotent.
"""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

FIELDS = {
	"Log Settings": [
		{
			"fieldname": "clear_scheduled_job_log_after",
			"fieldtype": "Int",
			"label": "Clear Scheduled Job Log After (Days)",
			"description": "Scheduled Job Logs older than this are deleted every day. Set 0 to keep them all.",
			"default": "90",
			"insert_after": "clear_activity_log_after",
		},
	],
	"Print Settings": [
		{
			"fieldname": "pdf_filename_prefix",
			"fieldtype": "Data",
			"label": "PDF File Name Prefix",
			"description": 'Added before the document name in the saved PDF / print file name (e.g. "ISOFT ERP - SINV-00001"). Leave blank for no prefix.',
			"default": "ISOFT ERP",
			"insert_after": "pdf_settings",
		},
	],
	"Sales Invoice": [
		{
			"fieldname": "is_printed",
			"fieldtype": "Check",
			"label": "Is Printed",
			"default": "0",
			"insert_after": "group_same_items",
			"allow_on_submit": 1,
			"no_copy": 1,
			"read_only": 1,
		},
	],
	"Journal Entry": [
		{
			"fieldname": "is_invoice_outstanding_reconciliation",
			"fieldtype": "Check",
			"label": "Is Invoice Outstanding Reconciliation",
			"default": "0",
			"depends_on": "eval:doc.is_invoice_outstanding_reconciliation",
			"insert_after": "voucher_type",
			"read_only": 1,
		},
	],
	"GL Entry": [
		{
			"fieldname": "is_outstanding_reconciliation",
			"fieldtype": "Select",
			"label": "Is Outstanding Reconciliation",
			"options": "No\nYes",
			"default": "No",
			"insert_after": "is_cancelled",
		},
	],
}

# (doctype, fieldname, property, value, property type)
PROPERTIES = [
	("Journal Entry", "finance_book", "read_only", 0, "Check"),
	("Journal Entry", "remark", "allow_on_submit", 1, "Check"),
]


def setup():
	fields = {}
	for doctype, rows in FIELDS.items():
		if not frappe.db.exists("DocType", doctype):
			continue
		meta = frappe.get_meta(doctype, cached=False)
		rows = [row for row in rows if not _is_core_field(meta, row["fieldname"])]
		if rows:
			fields[doctype] = [dict(row) for row in rows]

	if fields:
		create_custom_fields(fields, update=True)

	for doctype, fieldname, prop, value, prop_type in PROPERTIES:
		if frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field(fieldname):
			make_property_setter(doctype, fieldname, prop, value, prop_type, validate_fields_for_doctype=False)

	_seed_print_prefix()


def _is_core_field(meta, fieldname):
	field = meta.get_field(fieldname)
	return bool(field and not field.get("is_custom_field"))


def _seed_print_prefix():
	"""A new site starts with the default; a prefix someone cleared stays cleared."""
	stored = frappe.db.sql(
		"select value from tabSingles where doctype='Print Settings' and field='pdf_filename_prefix'"
	)
	if not stored:
		frappe.db.set_value("Print Settings", "Print Settings", "pdf_filename_prefix", "ISOFT ERP", update_modified=False)
