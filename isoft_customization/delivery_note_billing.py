"""Delivery Note billed by quantity: Stock Settings > Delivery Note Per Billed By = Qty.

ERPNext compares amounts, so a delivery invoiced at a lower price stays "To Bill". With
Qty, the billed percentage is billed quantity over delivered (less returned) quantity.
The billed quantity of each row is worked out right before the percentage.
"""
import frappe
from frappe.utils import flt

from isoft_customization.patching import wrap


def is_by_qty():
	return frappe.get_cached_doc("Stock Settings").get("delivery_note_per_billed_by") == "Qty"


def _update_billing_percentage(original, self, update_modified=True):
	if self.doctype != "Delivery Note" or not is_by_qty():
		return original(self, update_modified=update_modified)

	for row in self.get("items"):
		row.billed_qty = billed_qty(row)
		frappe.db.set_value(
			"Delivery Note Item", row.name, "billed_qty", row.billed_qty, update_modified=update_modified
		)
	self._update_percent_field(
		{
			"target_dt": "Delivery Note Item",
			"target_parent_dt": "Delivery Note",
			"target_parent_field": "per_billed",
			"target_ref_field": "qty - returned_qty",
			"target_field": "billed_qty",
			"name": self.name,
		},
		update_modified,
	)


def billed_qty(row):
	if row.si_detail and not row.so_detail:
		return flt(row.qty)  # made from the invoice
	if row.so_detail:
		return _share_of_order_row(row)
	return _invoiced("dn_detail = %s", row.name)


def _invoiced(condition, value):
	return flt(
		frappe.db.sql("select sum(qty) from `tabSales Invoice Item` where docstatus = 1 and " + condition, value)[0][0]
	)


def _share_of_order_row(row):
	"""What was invoiced straight from the order goes to its deliveries, oldest first.

	Same rule ERPNext uses for amounts (update_billed_amount_based_on_so).
	"""
	from_order = _invoiced("so_detail = %s and ifnull(dn_detail, '') = ''", row.so_detail)
	deliveries = frappe.db.sql(
		"""
		select item.name, item.qty, item.si_detail
		from `tabDelivery Note Item` item
		join `tabDelivery Note` note on note.name = item.parent
		where item.so_detail = %s and note.docstatus = 1 and note.is_return = 0
		order by note.posting_date, note.posting_time, note.name
		""",
		row.so_detail,
		as_dict=True,
	)
	own = {}
	for delivery in deliveries:
		own[delivery.name] = flt(delivery.qty) if delivery.si_detail else _invoiced("dn_detail = %s", delivery.name)
		if delivery.si_detail:
			from_order -= own[delivery.name]

	for delivery in deliveries:
		open_qty = flt(delivery.qty) - own[delivery.name]
		if from_order > 0 and open_qty > 0:
			taken = min(open_qty, from_order)
			own[delivery.name] += taken
			from_order -= taken
	return own.get(row.name, flt(row.get("billed_qty")))


def apply(*args, **kwargs):
	from erpnext.controllers.stock_controller import StockController

	wrap(StockController, "update_billing_percentage", _update_billing_percentage)
