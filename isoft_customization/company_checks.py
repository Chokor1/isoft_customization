"""Early checks on sales and purchase documents, so a mistake shows on save, not on submit.

- the posting date is not frozen (Accounts Settings);
- every account, cost centre, warehouse, serial number and POS Profile named on the
  document belongs to its company.

ERPNext makes most of these checks only when the ledger is written, after the whole
document has been entered, and never for a warehouse on an invoice that moves no stock.
"""
import frappe
from frappe import _
from frappe.utils import cint

from erpnext.accounts import general_ledger

ACCOUNTS = {
	"Sales Invoice": (
		("debit_to", "Debit To account"),
		("write_off_account", "Write Off Account"),
		("account_for_change_amount", "Account for Change Amount"),
	),
	"Purchase Invoice": (
		("credit_to", "Credit To account"),
		("write_off_account", "Write Off Account"),
		("cash_bank_account", "Cash/Bank Account"),
	),
}


def check_frozen_date(doc, method=None):
	general_ledger.check_freezing_date(doc.posting_date)


def check_pos_profile(doc, method=None):
	"""Runs before ERPNext copies the profile's accounts and cost centres to the invoice."""
	if not doc.get("pos_profile") or not doc.company:
		return
	company = frappe.get_cached_value("POS Profile", doc.pos_profile, "company")
	if company and company != doc.company:
		frappe.throw(
			_("POS Profile {0} belongs to company {1}, not {2}.").format(
				frappe.bold(doc.pos_profile), frappe.bold(company), frappe.bold(doc.company)
			),
			title=_("Invalid POS Profile"),
		)


def check_company(doc, method=None):
	_check_accounts(doc)
	if doc.doctype in ("Purchase Invoice", "Delivery Note"):
		_check_cost_centers(doc)
	if doc.doctype in ("Sales Invoice", "Purchase Invoice") and not cint(doc.update_stock):
		# With update_stock ERPNext checks them itself. Without it the warehouse is
		# still carried into any delivery or receipt made from this invoice.
		_check_warehouses(doc)
	if doc.doctype == "Sales Invoice":
		_check_serial_numbers(doc)


def _check_accounts(doc):
	for fieldname, label in ACCOUNTS.get(doc.doctype, ()):
		account = doc.get(fieldname)
		company = account and frappe.get_cached_value("Account", account, "company")
		if company and company != doc.company:
			frappe.throw(
				_("{0} {1} belongs to company {2}, not {3}.").format(
					_(label), frappe.bold(account), frappe.bold(company), frappe.bold(doc.company)
				),
				title=_("Invalid Account"),
			)


def _check_cost_centers(doc):
	for item in doc.get("items") or []:
		company = item.get("cost_center") and frappe.get_cached_value("Cost Center", item.cost_center, "company")
		if company and company != doc.company:
			frappe.throw(
				_("Row #{0}: Cost Center {1} does not belong to company {2}").format(
					frappe.bold(item.idx), frappe.bold(item.cost_center), frappe.bold(doc.company)
				)
			)


def _check_warehouses(doc):
	from erpnext.stock.utils import validate_disabled_warehouse, validate_warehouse_company

	warehouses = {
		item.get(fieldname)
		for item in doc.get("items") or []
		for fieldname in ("warehouse", "target_warehouse", "from_warehouse")
		if item.get(fieldname)
	}
	for warehouse in warehouses:
		validate_disabled_warehouse(warehouse)
		validate_warehouse_company(warehouse, doc.company)


def _check_serial_numbers(doc):
	from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos

	serial_nos = [no for item in doc.get("items") or [] if item.get("serial_no") for no in get_serial_nos(item.serial_no)]
	if not serial_nos:
		return

	foreign = frappe.get_all(
		"Serial No",
		filters={"name": ("in", serial_nos), "company": ("!=", doc.company)},
		fields=["name", "company"],
		limit=5,
	)
	if foreign:
		frappe.throw(
			_("Serial No {0} belongs to company {1}, not {2}.").format(
				frappe.bold(", ".join(row.name for row in foreign)), frappe.bold(foreign[0].company), frappe.bold(doc.company)
			),
			title=_("Invalid Serial No"),
		)
