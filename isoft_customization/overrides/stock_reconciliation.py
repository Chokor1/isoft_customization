"""Stock Reconciliation with our additions.

- Only the cost of serialized stock can change, even back-dated: see
  isoft_customization.serial_cost_reconciliation.
- Rows without a change stay, unless "Auto Remove Items With No Change" is ticked.
- Quantity 0 works on a serialized item and empties the warehouse.
- The Difference Account can come from the Stock Reconciliation Type.
"""
import frappe
from frappe import _
from frappe.utils import cint, cstr, flt

from erpnext.stock.doctype.stock_reconciliation import stock_reconciliation as core
from erpnext.stock.doctype.stock_reconciliation.stock_reconciliation import StockReconciliation

from isoft_customization import serial_cost_reconciliation as scr
from isoft_customization.overrides import stock_repost

stock_repost.apply()  # reposts run in the same process when called from scripts


@frappe.whitelist()
def get_difference_account(purpose, company):
	"""The type's own account, when it belongs to this company; otherwise ERPNext's choice."""
	account = frappe.db.get_value("Stock Reconciliation Type", purpose, "default_account")
	if account and frappe.get_cached_value("Account", account, "company") == company:
		return account
	return core.get_difference_account(purpose, company)


def is_zero_qty(row):
	"""Blank means "leave the quantity alone", so only a typed 0 counts."""
	return row.qty not in ("", None) and flt(row.qty) == 0


class IsoftStockReconciliation(StockReconciliation):
	def remove_items_with_no_change(self):
		if cint(self.get("auto_remove_items_with_no_change")):
			super(IsoftStockReconciliation, self).remove_items_with_no_change()
		self.prepare_zero_qty_serialized_rows()

	def prepare_zero_qty_serialized_rows(self):
		"""Clear the serial numbers of a row set to 0, and read what has to be issued out.

		The form fills Serial No with what is in stock, so 0 beside a list of serials is
		refused. A row made without the form has no current quantity either, and would
		post nothing while looking successful.
		"""
		cleared = []
		for row in self.items:
			if not is_zero_qty(row) or not frappe.db.get_value("Item", row.item_code, "has_serial_no"):
				continue
			# The balance is per warehouse, not per batch: leave a batched row as the form filled it.
			if not row.batch_no:
				self.set_current_stock(row)
			if row.serial_no:
				row.serial_no = None
				cleared.append(cstr(row.idx))

		if cleared:
			frappe.msgprint(
				_("Row #{0}: Quantity is 0, so the serial nos were cleared. Submitting this will remove all of them from the warehouse.").format(
					", ".join(cleared)
				),
				title=_("Note"),
				indicator="blue",
			)

	def set_current_stock(self, row):
		if flt(row.current_qty) and row.current_serial_no:
			return
		qty, rate, serial_nos = core.get_stock_balance(
			row.item_code, row.warehouse, self.posting_date, self.posting_time,
			with_valuation_rate=True, with_serial_no=True,
		)
		if not flt(row.current_qty):
			row.current_qty = qty
		if not row.current_serial_no:
			row.current_serial_no = serial_nos
		if row.current_valuation_rate in ("", None):
			row.current_valuation_rate = rate

	def validate_item(self, item_code, row):
		# ERPNext asks a serialized item for its serials; a row set to 0 has none to give.
		waived = is_zero_qty(row) and not row.serial_no
		if waived:
			row.serial_no = "-"
		try:
			super(IsoftStockReconciliation, self).validate_item(item_code, row)
		finally:
			if waived:
				row.serial_no = None

	def _without(self, rows, method):
		names = {r.name for r in rows}
		items = self.items
		self.items = [r for r in items if r.name not in names]
		try:
			if self.items:
				method()
		finally:
			self.items = items

	def update_stock_ledger(self):
		rows = scr.value_only_rows(self)
		if not rows:
			return super(IsoftStockReconciliation, self).update_stock_ledger()
		self._without(rows, super(IsoftStockReconciliation, self).update_stock_ledger)
		scr.post_value_only(self, rows)

	def make_sle_on_cancel(self):
		rows = scr.posted_value_only_rows(self)
		if not rows:
			return super(IsoftStockReconciliation, self).make_sle_on_cancel()
		self._without(rows, super(IsoftStockReconciliation, self).make_sle_on_cancel)
		scr.cancel_value_only(self, rows)
