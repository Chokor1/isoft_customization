"""Accounts in another currency than the company's.

erp.itec.ao keeps its books in USD and its taxes in Kwanza. ERPNext offers only tax
accounts in the company currency, and refuses default accounts in any other.
"""
import frappe
from frappe import _
from frappe.desk.reportview import get_match_cond
from frappe.desk.search import sanitize_searchfield

from isoft_customization.patching import wrap


def _tax_account_query(original, doctype, txt, searchfield, start, page_len, filters):
	# ERPNext's function gets this from a decorator; it goes into the query as is.
	sanitize_searchfield(searchfield)

	def accounts(by_type):
		return frappe.db.sql(
			"""
			select name, parent_account
			from `tabAccount`
			where docstatus != 2 {by_type} and is_group = 0
				and company = %(company)s and disabled = %(disabled)s
				and `{searchfield}` like %(txt)s {match}
			order by idx desc, name
			limit %(start)s, %(page_len)s
			""".format(
				by_type="and account_type in %(types)s" if by_type else "",
				searchfield=searchfield,
				match=get_match_cond("Account"),
			),
			{
				"types": filters.get("account_type"),
				"company": filters.get("company"),
				"disabled": filters.get("disabled", 0),
				"txt": "%{0}%".format(txt),
				"start": int(start),
				"page_len": int(page_len),
			},
		)

	return accounts(True) or accounts(False)


DEFAULT_ACCOUNTS = (
	"default_bank_account",
	"default_cash_account",
	"default_receivable_account",
	"default_payable_account",
	"default_expense_account",
	"default_income_account",
	"stock_received_but_not_billed",
	"stock_adjustment_account",
	"expenses_included_in_valuation",
	"default_payroll_payable_account",
)


def _validate_default_accounts(original, self):
	"""ERPNext's check without the currency part."""
	for fieldname in DEFAULT_ACCOUNTS:
		account = self.get(fieldname)
		if account and frappe.db.get_value("Account", account, "company") != self.name:
			frappe.throw(_("Account {0} does not belong to company: {1}").format(account, self.name))


def apply(*args, **kwargs):
	from erpnext.controllers import queries
	from erpnext.setup.doctype.company.company import Company

	wrap(queries, "tax_account_query", _tax_account_query)
	wrap(Company, "validate_default_accounts", _validate_default_accounts)
