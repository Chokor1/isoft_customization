"""Customers and suppliers: their own account, and one NIF each.

Accounts Settings > Party Account Setting:

* Enable Party Account Validation: an invoice only takes an account listed on the
  customer or supplier for that company (till sales are exempt), and an account already
  used in the ledger cannot be taken off the list.
* Unique Tax ID: two customers, or two suppliers, cannot have the same NIF. The NIF in
  Skip Default Tax ID (for example 999999999) may be used by many.
"""
import frappe
from frappe import _
from frappe.utils import cint


def _setting(fieldname):
	return frappe.get_cached_doc("Accounts Settings").get(fieldname)


def strip_tax_id(doc, method=None):
	if doc.get("tax_id"):
		doc.tax_id = doc.tax_id.strip()


def validate_party(doc, method=None):
	if cint(_setting("enable_party_account_validation")):
		_check_removed_accounts(doc)
	if cint(_setting("unique_tax_id")):
		_check_tax_id(doc)


def _check_removed_accounts(doc):
	if doc.is_new():
		return
	before = frappe.get_all(
		"Party Account", filters={"parenttype": doc.doctype, "parent": doc.name}, pluck="account"
	)
	used = [
		account
		for account in sorted(set(before) - {row.account for row in doc.get("accounts")})
		if frappe.db.exists("GL Entry", {"party_type": doc.doctype, "party": doc.name, "account": account})
	]
	if used:
		frappe.throw(
			_("Cannot remove account {0} because it is already used in the ledger for {1} {2}.").format(
				frappe.bold(", ".join(used)), _(doc.doctype), frappe.bold(doc.name)
			)
		)


def _check_tax_id(doc):
	tax_id = (doc.get("tax_id") or "").strip()
	if not tax_id or tax_id == (_setting("skip_default_tax_id") or "").strip():
		return
	other = frappe.db.get_value(doc.doctype, {"tax_id": tax_id, "name": ["!=", doc.name or ""]}, "name")
	if other:
		frappe.throw(_("Tax ID {0} is already used by {1} {2}.").format(
			frappe.bold(tax_id), _(doc.doctype), frappe.get_desk_link(doc.doctype, other)
		))


def validate_sales_invoice(doc, method=None):
	if not doc.pos_profile and not doc.is_pos:
		_check_account("Customer", doc.customer, doc.debit_to, doc.company)


def validate_purchase_invoice(doc, method=None):
	_check_account("Supplier", doc.supplier, doc.credit_to, doc.company)


def _check_account(party_type, party, account, company):
	if not cint(_setting("enable_party_account_validation")):
		return
	# Accounts are listed per company, so the company is part of the match.
	filters = {"parenttype": party_type, "parent": party, "account": account, "company": company}
	if not frappe.db.exists("Party Account", filters):
		frappe.throw(
			_("Account '{0}' is not assigned to {1} '{2}' for company '{3}'.").format(
				account, _(party_type), party, company
			)
		)


def fill_supplier(doc, method=None):
	"""GL Entry: supplier of a payable line that names none, from the supplier's own account.

	Landed costs may be booked on a Payable account, and those lines have no supplier
	field. ERPNext refuses them. Where the account belongs to exactly one supplier the
	line goes to that supplier; otherwise ERPNext's message stands.
	"""
	if doc.party or not doc.account or doc.voucher_type == "Period Closing Voucher":
		return
	if frappe.get_cached_value("Account", doc.account, "account_type") != "Payable":
		return
	suppliers = frappe.get_all(
		"Party Account",
		filters={"parenttype": "Supplier", "account": doc.account, "company": doc.company},
		pluck="parent", distinct=True, limit=2,
	)
	if len(suppliers) == 1:
		doc.party_type, doc.party = "Supplier", suppliers[0]
