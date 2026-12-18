"""Total Lines and Total Quantity beside the Scan Barcode box.

Every document below shows, next to the scan box, how many lines its items table has
and the sum of their quantities, live while scanning (public/js/scan_totals.js).

* Total Lines is a new field everywhere.
* Total Quantity is ERPNext's own `total_qty` where the document has it; v13 cannot
  reorder standard fields, so the script moves that control on the form. The documents
  without one get `isoft_total_qty`.

The fields are stored so lists and reports can use them. They are allow_on_submit (and
read only): opening a document submitted before they existed fills them in the browser,
and without it the next Update would be refused for changing a submitted field.
"""
from __future__ import unicode_literals

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt, now

LINES = "isoft_total_lines"
QTY = "isoft_total_qty"

# Same list in hooks.py (doc_events) and public/js/scan_totals.js.
DOCTYPES = (
	"Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Sales POS Invoice",
	"Request for Quotation", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice",
	"Material Request", "Stock Entry", "Stock Reconciliation",
)


def get_custom_fields():
	fields = {}
	for doctype in DOCTYPES:
		if not frappe.db.exists("DocType", doctype):
			continue
		standard = [df.fieldname for df in frappe.get_meta(doctype).fields if not df.get("is_custom_field")]
		common = {"read_only": 1, "allow_on_submit": 1, "no_copy": 1, "print_hide": 1}
		rows = [dict(
			common, fieldname=LINES, fieldtype="Int", label="Total Lines",
			# above the table when the document has no scan box
			insert_after="scan_barcode" if "scan_barcode" in standard else standard[standard.index("items") - 1],
		)]
		if "total_qty" not in standard:
			rows.append(dict(common, fieldname=QTY, fieldtype="Float", label="Total Quantity", insert_after=LINES))
		fields[doctype] = rows
	return fields


def setup_custom_fields():
	"""Idempotent; runs from after_migrate."""
	fields = get_custom_fields()
	missing = {
		doctype
		for doctype, rows in fields.items()
		for row in rows
		if not frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": row["fieldname"]})
	}
	create_custom_fields(fields, update=True)

	# Form meta is cached in the browser by DocType.modified.
	for doctype in missing:
		frappe.db.set_value("DocType", doctype, "modified", now(), update_modified=False)
		frappe.clear_cache(doctype=doctype)


def set_totals(doc, method=None):
	items = doc.get("items") or []
	if doc.meta.has_field(LINES):
		doc.set(LINES, len(items))
	if doc.meta.has_field(QTY):
		doc.set(QTY, flt(sum(flt(d.qty) for d in items), doc.precision(QTY)))
