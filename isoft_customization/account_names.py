"""Account and cost center names without the " - ABBR" of the company.

Company > Add Abbr to Account Name. On by default, which is ERPNext's own naming.
"""
import frappe
from frappe.utils import cstr

from isoft_customization.patching import wrap


def _uses_abbr(company):
	value = frappe.get_cached_doc("Company", company).get("add_abbr_to_account_name") if company else None
	return value is None or bool(int(value))


def _name(number, title):
	parts = [cstr(number).strip(), title.strip()]
	return " - ".join(part for part in parts if part)


def _get_account_autoname(original, account_number, account_name, company):
	if _uses_abbr(company):
		return original(account_number, account_name, company)
	return _name(account_number, account_name)


def _get_autoname_with_number(original, number_value, doc_title, name, company):
	# With a name given, ERPNext takes the last part from that name.
	if name or _uses_abbr(company):
		return original(number_value, doc_title, name, company)
	return _name(number_value, doc_title)


def apply(*args, **kwargs):
	from erpnext.accounts import utils
	from erpnext.accounts.doctype.account import account

	wrap(account, "get_account_autoname", _get_account_autoname)
	wrap(utils, "get_autoname_with_number", _get_autoname_with_number)
