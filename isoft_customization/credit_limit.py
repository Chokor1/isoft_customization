"""Customer credit limit on Sales Invoices, POS sales included.

ERPNext checks the limit when an invoice is submitted. ISOFT also checks it on save, so
the user learns about it before the invoice is ready. What counts is the unpaid part:

* a sale on credit at the till respects the limit, like any other invoice;
* a till sale paid in full adds no debt, so it goes through even for a customer who is
  already over the limit.
"""
import functools

import frappe
from frappe.utils import cint, flt

_MARK = "_isoft_credit_limit"


def unpaid_amount(doc):
	"""What this invoice adds to the customer's debt, in company currency."""
	total = flt(doc.base_rounded_total) or flt(doc.base_grand_total)
	# Tax the customer withholds is never owed to us (isoft_angola_tax_compliance).
	paid = flt(doc.get("atc_base_total_withholding_amount"))
	if cint(doc.is_pos):
		paid += flt(doc.base_paid_amount) - flt(doc.base_change_amount) + flt(doc.base_write_off_amount)
		if cint(doc.redeem_loyalty_points):
			paid += flt(doc.loyalty_amount)
	return flt(total - paid, 2)


def _adds_debt(doc):
	return not cint(doc.is_pos) or unpaid_amount(doc) > 0


def before_save(doc, method=None):
	from erpnext.selling.doctype.customer.customer import check_credit_limit

	if doc.docstatus or cint(doc.is_return) or not doc.customer or not _adds_debt(doc):
		return

	bypass = frappe.db.get_value(
		"Customer Credit Limit",
		{"parent": doc.customer, "parenttype": "Customer", "company": doc.company},
		"bypass_credit_limit_check",
	)
	# Lines from an order or a delivery note were checked there, and already count as debt.
	if bypass or any(not (row.sales_order or row.delivery_note) for row in doc.get("items")):
		check_credit_limit(doc.customer, doc.company, bypass, unpaid_amount(doc))


def apply(*args, **kwargs):
	"""ERPNext's own check on submit: skipped for a till sale paid in full."""
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice

	original = SalesInvoice.check_credit_limit
	if getattr(original, _MARK, False):
		return

	@functools.wraps(original)
	def check_credit_limit(self, *args, **kwargs):
		if _adds_debt(self):
			return original(self, *args, **kwargs)

	setattr(check_credit_limit, _MARK, True)
	SalesInvoice.check_credit_limit = check_credit_limit
