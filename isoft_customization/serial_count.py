"""Sales Invoice that moves stock: as many serial numbers as units, checked on save."""
import frappe
from frappe import _
from frappe.utils import cint, flt


def before_save(doc, method=None):
	from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos

	if not cint(doc.update_stock):
		return

	for row in doc.get("items"):
		if not row.item_code or not frappe.get_cached_value("Item", row.item_code, "has_serial_no"):
			continue

		# Serials follow the stock unit: 1 box of 10 needs 10.
		expected = abs(flt(row.stock_qty) or flt(row.qty) * (flt(row.conversion_factor) or 1))
		found = len(get_serial_nos(row.serial_no))
		if found != expected:
			frappe.throw(
				_("Row #{0}: item {1} needs {2} serial numbers, but {3} were entered.").format(
					row.idx, frappe.bold(row.item_code), frappe.bold(frappe.format(expected, "Float") if expected % 1 else cint(expected)), frappe.bold(found)
				),
				title=_("Serial Numbers"),
			)
