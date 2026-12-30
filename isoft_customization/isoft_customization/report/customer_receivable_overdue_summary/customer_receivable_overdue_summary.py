# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("to_date"):
		filters.to_date = today()

	columns = get_columns()
	data = get_data(filters)
	return columns, data


def get_columns():
	return [
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 160},
		{"label": _("Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 240},
		{"label": _("Customer"), "fieldname": "party", "fieldtype": "Link", "options": "Customer", "width": 160},
		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 200},
		{"label": _("Balance"), "fieldname": "balance", "fieldtype": "Currency", "width": 130},
		{"label": _("Not Overdue"), "fieldname": "not_overdue", "fieldtype": "Currency", "width": 130},
		{"label": _("Overdue"), "fieldname": "overdue", "fieldtype": "Currency", "width": 130},
		{"label": _("Outstanding (Invoices)"), "fieldname": "outstanding_total", "fieldtype": "Currency", "width": 160},
		{"label": _("Unaged / Non-Invoice"), "fieldname": "difference", "fieldtype": "Currency", "width": 170},
	]


def get_data(filters):
	gl_conditions, si_conditions, outer_conditions, values = get_conditions(filters)

	outer_where = f"WHERE {outer_conditions}" if outer_conditions else ""

	# Both sides are aggregated per company and per receivable account, and the
	# join matches on all three keys. Aggregating the invoice side by customer
	# alone would attach one customer's outstanding across every company to each
	# company's ledger row, and would repeat it on every receivable account the
	# customer uses within a company.
	return frappe.db.sql(
		f"""
		SELECT
			gl.company,
			gl.account,
			gl.party,
			c.customer_name,
			gl.balance,
			IFNULL(si.not_overdue, 0) AS not_overdue,
			IFNULL(si.overdue, 0) AS overdue,
			IFNULL(si.not_overdue, 0) + IFNULL(si.overdue, 0) AS outstanding_total,
			gl.balance - (IFNULL(si.not_overdue, 0) + IFNULL(si.overdue, 0)) AS difference
		FROM (
			SELECT
				gle.company,
				gle.account,
				gle.party,
				SUM(gle.debit_in_account_currency - gle.credit_in_account_currency) AS balance
			FROM `tabGL Entry` gle
			WHERE {gl_conditions}
			GROUP BY gle.company, gle.account, gle.party
			HAVING ABS(balance) >= %(min_balance)s
		) gl
		LEFT JOIN (
			SELECT
				si.company,
				si.debit_to AS account,
				si.customer,
				SUM(CASE WHEN si.due_date < %(to_date)s THEN si.outstanding_amount ELSE 0 END) AS overdue,
				SUM(CASE WHEN si.due_date >= %(to_date)s OR si.due_date IS NULL THEN si.outstanding_amount ELSE 0 END) AS not_overdue
			FROM `tabSales Invoice` si
			WHERE {si_conditions}
			GROUP BY si.company, si.debit_to, si.customer
		) si
			ON gl.party = si.customer
			AND gl.company = si.company
			AND gl.account = si.account
		LEFT JOIN `tabCustomer` c ON c.name = gl.party
		{outer_where}
		ORDER BY gl.company, gl.balance DESC
		""",
		values,
		as_dict=True,
	)


def get_conditions(filters):
	values = {
		"to_date": filters.to_date,
		"min_balance": flt(filters.get("min_balance") or 0),
	}

	# --- GL Entry (ledger balance) side ---
	gl = [
		"gle.is_cancelled = 0",
		"gle.party_type = 'Customer'",
		"gle.party IS NOT NULL AND gle.party != ''",
		"gle.posting_date <= %(to_date)s",
	]
	if filters.get("from_date"):
		gl.append("gle.posting_date >= %(from_date)s")
		values["from_date"] = filters.from_date
	if filters.get("company"):
		gl.append("gle.company = %(company)s")
		values["company"] = filters.company
	if filters.get("party"):
		gl.append("gle.party = %(party)s")
		values["party"] = filters.party

	# Account selection: exact account > account prefix > all Receivable-type accounts
	if filters.get("account"):
		gl.append("gle.account = %(account)s")
		values["account"] = filters.account
	elif filters.get("account_like"):
		gl.append("gle.account LIKE %(account_like)s")
		values["account_like"] = f"{filters.account_like}%"
	else:
		gl.append(
			"""gle.account IN (
				SELECT name FROM `tabAccount`
				WHERE account_type = 'Receivable'
				{company_filter}
			)""".format(company_filter=" AND company = %(company)s" if filters.get("company") else "")
		)

	# --- Sales Invoice (overdue split) side ---
	si = [
		"si.docstatus = 1",
		"si.outstanding_amount > 0",
		"si.posting_date <= %(to_date)s",
	]
	if filters.get("company"):
		si.append("si.company = %(company)s")
	if filters.get("party"):
		si.append("si.customer = %(party)s")

	# --- Outer (post-join) conditions on computed columns ---
	outer = []
	if filters.get("only_outstanding"):
		outer.append("(IFNULL(si.not_overdue, 0) + IFNULL(si.overdue, 0)) > 0")

	return " AND ".join(gl), " AND ".join(si), " AND ".join(outer), values
