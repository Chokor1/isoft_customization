"""Outstanding amount of a Sales Invoice whose credit note sits on another receivable account.

A sale at the till may post to the general customer account and its credit note to the
customer's own account. ERPNext adds up only the invoice's account and the one being
posted, so the credit note did not lower the invoice. Three changes:

* the outstanding amount adds up every receivable account with entries for the invoice;
* a normal (not till) credit note also refreshes the invoice it returns;
* common party accounting clears what is really left after the postings. The invoice in
  memory still shows the full total, without the IVA cativo or retenção already withheld,
  and ERPNext then refused its own entry as more than the outstanding amount.
"""
import frappe
from frappe.utils import cint, flt

from isoft_customization.patching import wrap


def _update_outstanding_amt(original, account, party_type, party, against_voucher_type, against_voucher, on_cancel=False):
	if against_voucher_type != "Sales Invoice":
		return original(account, party_type, party, against_voucher_type, against_voucher, on_cancel)

	accounts = {account, frappe.db.get_value("Sales Invoice", against_voucher, "debit_to")}
	party_filter = "and gle.party_type = %(party_type)s and gle.party = %(party)s" if party_type and party else ""
	balance = frappe.db.sql(
		"""
		select sum(gle.debit_in_account_currency) - sum(gle.credit_in_account_currency)
		from `tabGL Entry` gle
		left join `tabAccount` acc on acc.name = gle.account
		where gle.against_voucher_type = 'Sales Invoice' and gle.against_voucher = %(invoice)s
			and gle.voucher_type != 'Invoice Discounting'
			and (acc.account_type = 'Receivable' or gle.account in %(accounts)s)
			{0}
		""".format(party_filter),
		{
			"invoice": against_voucher,
			"accounts": [a for a in accounts if a] or [""],
			"party_type": party_type,
			"party": party,
		},
	)[0][0]

	invoice = frappe.get_doc("Sales Invoice", against_voucher)
	invoice.outstanding_amount = flt(balance)
	frappe.db.set_value("Sales Invoice", against_voucher, "outstanding_amount", invoice.outstanding_amount)
	invoice.set_status(update=True)


def _make_gl_entries(original, self, gl_entries=None, from_repost=False):
	if not gl_entries:
		gl_entries = self.get_gl_entries()
	result = original(self, gl_entries, from_repost) if gl_entries else original(self, from_repost=from_repost)

	till_or_write_off = cint(self.is_pos) or self.write_off_account or cint(self.redeem_loyalty_points)
	if gl_entries and cint(self.is_return) and self.return_against and not till_or_write_off:
		from erpnext.accounts.doctype.gl_entry.gl_entry import update_outstanding_amt

		debit_to = frappe.db.get_value("Sales Invoice", self.return_against, "debit_to")
		if debit_to:
			update_outstanding_amt(debit_to, "Customer", self.customer, self.doctype, self.return_against)
	return result


def _process_common_party_accounting(original, self):
	if self.doctype in ("Sales Invoice", "Purchase Invoice"):
		self.outstanding_amount = flt(frappe.db.get_value(self.doctype, self.name, "outstanding_amount"))
	return original(self)


def apply(*args, **kwargs):
	from erpnext.accounts.doctype.gl_entry import gl_entry
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice
	from erpnext.controllers.accounts_controller import AccountsController

	wrap(gl_entry, "update_outstanding_amt", _update_outstanding_amt)
	wrap(SalesInvoice, "make_gl_entries", _make_gl_entries)
	wrap(AccountsController, "process_common_party_accounting", _process_common_party_accounting)
