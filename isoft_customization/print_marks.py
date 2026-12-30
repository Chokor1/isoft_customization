"""Two functions the Sales Invoice print formats call by name: mark_as_printed and getsumreturned.

They keep their old names (see `jenv` in hooks.py), so no print format needs a change.
"""
import frappe
from frappe.utils import flt


def getsumreturned(docname):
	"""Text of a credit note: did the returns so far cancel the invoice, or only change it?

	For print formats only. It was once open to every logged-in user and put `docname`
	straight into the SQL.
	"""
	note = frappe.db.get_value("Sales Invoice", docname, ["return_against", "creation"], as_dict=True)
	if not note or not note.return_against:
		return "Modificaçao de Factura"

	left = frappe.db.sql(
		"""select sum(rounded_total) from `tabSales Invoice`
		where (name = %(original)s or return_against = %(original)s) and creation <= %(creation)s""",
		{"original": note.return_against, "creation": note.creation},
	)[0][0]
	return "Modificaçao de Factura" if int(flt(left)) else "Anulaçao de Factura"


@frappe.whitelist()
def mark_as_printed(docname):
	# Called while the print is being rendered. It must never raise: an exception here
	# breaks the print and the page falls back to the unrendered "{{ body }}" wrapper.
	try:
		if (
			docname
			and frappe.db.exists("Sales Invoice", docname)
			and frappe.has_permission("Sales Invoice", "write", doc=docname)
		):
			# update_modified=False: the invoice may be open or being saved elsewhere.
			frappe.db.set_value("Sales Invoice", docname, "is_printed", 1, update_modified=False)
			# Printing is a GET request, which Frappe does not commit by itself.
			frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "mark_as_printed failed")
	return ""


def reset_on_insert(doc, method=None):
	"""A new invoice, also a duplicate of a printed one, was never printed."""
	doc.is_printed = 0
