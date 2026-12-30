"""How ISOFT treats a return, kept outside ERPNext.

* A Credit Note keeps what it was made with: item details, prices and pricing rules are
  not worked out again on save. A Debit Note does not get its pricing rules applied again.
* A return keeps the Item Tax Template of its lines, even when the item has another one now.
* Lines of items without stock are not checked against the original document.
* Quantity 0 is only allowed on a Credit Note (Sales Invoice), not on other returns.

v13 has no hook inside these functions, so they are wrapped at runtime from
before_request / before_job. Idempotent.
"""
import functools

import erpnext
import frappe
from frappe.utils import cint

_MARK = "_isoft_sales_return_rules"


def apply(*args, **kwargs):
	from erpnext.controllers import sales_and_purchase_return
	from erpnext.controllers.accounts_controller import AccountsController
	from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals

	if getattr(sales_and_purchase_return.validate_returned_items, _MARK, False):
		return

	AccountsController.validate = _wrap(AccountsController.validate, _validate)
	AccountsController.set_missing_item_details = _wrap(
		AccountsController.set_missing_item_details, _set_missing_item_details
	)
	calculate_taxes_and_totals.validate_item_tax_template = _wrap(
		calculate_taxes_and_totals.validate_item_tax_template, _validate_item_tax_template
	)
	# Last: it carries the mark that says everything above is in place.
	sales_and_purchase_return.validate_returned_items = _wrap(
		sales_and_purchase_return.validate_returned_items, _validate_returned_items
	)


def _wrap(original, wrapper):
	@functools.wraps(original)
	def wrapped(*args, **kwargs):
		return wrapper(original, *args, **kwargs)

	setattr(wrapped, _MARK, True)
	return wrapped


def _validate(original, self, *args, **kwargs):
	if self.get("is_return") and self.doctype != "Sales Invoice" and not self.get("is_debit_note"):
		self.validate_qty_is_not_zero()
	return original(self, *args, **kwargs)


def _validate_item_tax_template(original, self, *args, **kwargs):
	if self.doc.get("is_return"):
		return
	return original(self, *args, **kwargs)


def _validate_returned_items(original, doc, *args, **kwargs):
	rows = doc.get("items") or []
	checked = [row for row in rows if not row.item_code or _is_stock_item(row.item_code)]
	if len(checked) == len(rows):
		return original(doc, *args, **kwargs)

	if not checked:
		return

	doc.items = checked
	try:
		return original(doc, *args, **kwargs)
	finally:
		doc.items = rows


def _is_stock_item(item_code):
	return cint(frappe.get_cached_value("Item", item_code, "is_stock_item"))


def _set_missing_item_details(original, self, *args, **kwargs):
	if not self.get("is_return") or self.doctype not in ("Sales Invoice", "Purchase Invoice"):
		return original(self, *args, **kwargs)

	keep = self.doctype == "Sales Invoice"
	before = [(row, dict(row.__dict__)) for row in self.get("items") or [] if row.get("item_code")] if keep else []

	# On the document, not the class: only this save skips the pricing rules.
	self.__dict__["apply_pricing_rule_on_items"] = lambda *a, **k: None
	try:
		result = original(self, *args, **kwargs)
	finally:
		self.__dict__.pop("apply_pricing_rule_on_items", None)

	for row, values in before:
		is_fixed_asset = row.get("is_fixed_asset")
		row.__dict__.clear()
		row.__dict__.update(values)
		if row.meta.get_field("is_fixed_asset"):
			row.is_fixed_asset = is_fixed_asset
		if row.meta.get_field("cost_center") and not row.get("cost_center"):
			row.cost_center = self.get("cost_center") or erpnext.get_default_cost_center(self.company)

	return result
