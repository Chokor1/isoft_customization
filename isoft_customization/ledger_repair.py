"""Repair a submitted Sales Invoice that has no ledger entries.

System Managers only, and only what is really missing is posted: an invoice that has
its entries is refused, so nothing can be posted twice.
"""
import frappe
from frappe import _
from frappe.utils import cint, flt


@frappe.whitelist()
def get_missing(name):
	"""{"stock": bool, "accounts": bool} for the button on the form."""
	frappe.only_for("System Manager")
	return _missing(frappe.get_doc("Sales Invoice", name))


@frappe.whitelist()
def rebuild(name):
	frappe.only_for("System Manager")
	# Holds the row, so a second click waits and then finds the ledger complete.
	frappe.db.get_value("Sales Invoice", name, "name", for_update=True)
	invoice = frappe.get_doc("Sales Invoice", name)

	if invoice.docstatus != 1:
		frappe.throw(_("Only a submitted Sales Invoice can be repaired."))

	missing = _missing(invoice)
	if not (missing["stock"] or missing["accounts"]):
		frappe.throw(_("{0} already has its ledger entries. Nothing was changed.").format(frappe.bold(name)))

	if missing["stock"]:
		invoice.update_stock_ledger()
	if missing["accounts"]:
		invoice.make_gl_entries()
	if missing["stock"]:
		invoice.repost_future_sle_and_gle()
		invoice.update_serial_no()
	if not cint(invoice.is_return):
		invoice.update_billing_status_for_zero_amount_refdoc("Delivery Note")
		invoice.update_billing_status_for_zero_amount_refdoc("Sales Order")
		if missing["accounts"] and not cint(invoice.is_pos):
			invoice.update_against_document_in_jv()

	invoice.add_comment("Info", _("rebuilt the missing ledger entries"))
	return missing


def _missing(invoice):
	if invoice.docstatus != 1:
		return {"stock": False, "accounts": False}

	return {
		"stock": bool(cint(invoice.update_stock) and _has_stock_items(invoice) and not _entries("Stock Ledger Entry", invoice)),
		# An invoice of 0.00 posts nothing, which is correct.
		"accounts": bool(flt(invoice.base_grand_total) and not _entries("GL Entry", invoice)),
	}


def _entries(doctype, invoice):
	return frappe.db.exists(doctype, {"voucher_type": invoice.doctype, "voucher_no": invoice.name, "is_cancelled": 0})


def _has_stock_items(invoice):
	codes = {row.item_code for row in (invoice.get("items") or []) + (invoice.get("packed_items") or []) if row.item_code}
	return bool(codes and frappe.db.exists("Item", {"name": ("in", list(codes)), "is_stock_item": 1}))
