"""Payment Entry: advances without an invoice, and invoices in another currency than the company.

* "Is Advance" lets a customer receipt be saved without a reference (field and rule in
  core_fields.py).
* The part of a payment set against an invoice is in company currency, so it is rounded
  like one. ERPNext uses the precision of the payment's own currency.
* No exchange difference is booked on advances: the advances on older invoices have no
  exchange rate saved, and ERPNext would post the whole advance as a loss.
"""
from isoft_customization.patching import wrap

_FLAG = "isoft_company_currency_rounding"


def _add_party_gl_entries(original, self, gl_entries):
	self.flags[_FLAG] = True
	try:
		return original(self, gl_entries)
	finally:
		self.flags.pop(_FLAG, None)


def _precision(original, self, fieldname, *args, **kwargs):
	if fieldname == "paid_amount" and self.flags.get(_FLAG):
		fieldname = "base_paid_amount"
	return original(self, fieldname, *args, **kwargs)


def _set_advance_gain_or_loss(original, self):
	return


def apply(*args, **kwargs):
	from erpnext.accounts.doctype.payment_entry.payment_entry import PaymentEntry
	from erpnext.controllers.accounts_controller import AccountsController

	wrap(PaymentEntry, "add_party_gl_entries", _add_party_gl_entries)
	# Inherited from Document: wrapped on this class only.
	wrap(PaymentEntry, "precision", _precision)
	wrap(AccountsController, "set_advance_gain_or_loss", _set_advance_gain_or_loss)
