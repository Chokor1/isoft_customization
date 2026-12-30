"""Stock Entry: item and serial checks run on submit only, after the batches are made.

ERPNext runs them first, on every save, and refuses a row whose batch it is about to
create itself. Drafts can be saved incomplete.
"""
import frappe

from erpnext.stock.doctype.stock_entry.stock_entry import StockEntry


class IsoftStockEntry(StockEntry):
	_checks_wait = False

	def validate(self):
		self._checks_wait = True
		try:
			super(IsoftStockEntry, self).validate()
		finally:
			self._checks_wait = False

	def make_batches(self, warehouse_field):
		# ERPNext calls this from validate, on submit only.
		super(IsoftStockEntry, self).make_batches(warehouse_field)
		if self._checks_wait:
			self._checks_wait = False
			self.validate_item()
			self.clean_serial_nos()
			self.validate_duplicate_serial_no()

	def validate_item(self):
		if not self._checks_wait:
			super(IsoftStockEntry, self).validate_item()
			return
		# That check also fills in the unit, which is required on a draft too. Entries
		# made by code (opening stock, batch split) come without one.
		for row in self.get("items"):
			if row.item_code and not row.uom:
				row.uom = row.stock_uom = frappe.get_cached_value("Item", row.item_code, "stock_uom")
				row.conversion_factor = row.conversion_factor or 1

	def clean_serial_nos(self):
		if not self._checks_wait:
			super(IsoftStockEntry, self).clean_serial_nos()

	def validate_duplicate_serial_no(self):
		if not self._checks_wait:
			super(IsoftStockEntry, self).validate_duplicate_serial_no()
