"""Quotation that can be invoiced directly.

Adds the statuses Partially Invoiced and Invoiced, from the submitted Sales Invoice lines
that name the quotation (`prevdoc_docname`). An invoice wins over a Sales Order.
"""
import frappe
from frappe import _
from frappe.utils import flt

from erpnext.selling.doctype.quotation.quotation import Quotation


class IsoftQuotation(Quotation):
	def get_invoiced_status(self):
		billed = dict(
			frappe.db.sql(
				"""select item_code, sum(qty) from `tabSales Invoice Item`
				where prevdoc_docname = %s and docstatus = 1 group by item_code""",
				self.name,
			)
		)
		# Credit notes carry the link too, so a fully credited quotation is open again.
		if not any(flt(qty) > 0 for qty in billed.values()):
			return None

		quoted = {}
		for row in self.get("items"):
			quoted[row.item_code] = quoted.get(row.item_code, 0) + flt(row.qty)

		if all(flt(billed.get(item)) >= qty for item, qty in quoted.items()):
			return "Invoiced"
		return "Partially Invoiced"

	def set_status(self, update=False, status=None, update_modified=True):
		super().set_status(update=update, status=status, update_modified=update_modified)

		if self.is_new() or self.docstatus != 1:
			return
		invoiced = self.get_invoiced_status()
		if invoiced and self.status != invoiced:
			self.status = invoiced
			if update:
				self.db_set("status", invoiced, update_modified=update_modified)


def get_dashboard_data(data):
	if not any("Sales Invoice" in group.get("items", []) for group in data.get("transactions", [])):
		data["transactions"].insert(1, {"label": _("Sales Invoice"), "items": ["Sales Invoice"]})
	return data
