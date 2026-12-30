"""General Ledger with our statement layout and four extras. ERPNext's own report is untouched.

- account currency columns (debit and credit as posted);
- remarks on the printed statement;
- the voucher filter also finds the delivery notes and the VAT exemption journal of an invoice;
- clearing journals can be hidden (see outstanding_reconciliation_mark.py).

The calculation is ERPNext's: `core` is a private copy of its module, so what is changed
here never reaches the official report.
"""
import importlib.util

import frappe
from frappe import _

from erpnext.accounts.report.general_ledger import general_ledger as official

_spec = importlib.util.spec_from_file_location(__name__ + "_core", official.__file__)
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)

_get_conditions = core.get_conditions
_get_columns = core.get_columns


def execute(filters=None):
	return core.execute(filters)


def get_accountwise_gle(*args, **kwargs):
	# Through the official module: isoft_angola_tax_compliance splits party lines there.
	return official.get_accountwise_gle(*args, **kwargs)


def get_conditions(filters):
	voucher_no = filters.get("voucher_no")
	is_invoice = voucher_no and frappe.db.exists("Sales Invoice", voucher_no)
	if is_invoice:
		filters = frappe._dict(filters)
		filters.pop("voucher_no")

	conditions = _get_conditions(filters)

	if is_invoice:
		conditions += """ and (
			voucher_no = %(voucher_no)s
			or (voucher_type = 'Delivery Note' and voucher_no in (
				select name from `tabDelivery Note` where sales_mapped_identity = %(voucher_no)s))
			or (voucher_type = 'Journal Entry' and voucher_no in (
				select je.name from `tabJournal Entry` je
				inner join `tabJournal Entry Account` row on row.parent = je.name
				where je.is_vat_exemption = 1 and row.reference_type = 'Sales Invoice'
					and row.reference_name = %(voucher_no)s))
		)"""

	if filters.get("hide_outstanding_reconciliation"):
		conditions += " and ifnull(is_outstanding_reconciliation, 'No') != 'Yes'"

	return conditions


def get_columns(filters):
	columns = _get_columns(filters)
	if not filters.get("show_amount_in_account_currency"):
		return columns

	at = next((i for i, column in enumerate(columns) if column.get("fieldname") == "voucher_type"), len(columns))
	columns[at:at] = [
		{"label": _("Account Currency"), "fieldname": "account_currency", "fieldtype": "Data", "width": 50},
		{
			"label": _("Debit In Account Currency"),
			"fieldname": "debit_in_account_currency",
			"fieldtype": "Float",
			"width": 100,
		},
		{
			"label": _("Credit In Account Currency"),
			"fieldname": "credit_in_account_currency",
			"fieldtype": "Float",
			"width": 100,
		},
	]
	return columns


core.get_accountwise_gle = get_accountwise_gle
core.get_conditions = get_conditions
core.get_columns = get_columns
