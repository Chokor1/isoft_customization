import frappe
from frappe.utils import getdate
from dateutil.relativedelta import relativedelta

def execute(filters=None):
	if not filters:
		filters = {}

	from_date = getdate(filters.get("from_date"))
	to_date = getdate(filters.get("to_date"))
	company = filters.get("company")
	range_type = filters.get("range") or "Monthly"

	columns = get_columns()
	data = []

	current = from_date
	index = 1

	while current <= to_date:
		period_end = get_period_end(current, range_type)
		if period_end > to_date:
			period_end = to_date

		sales_total = get_total("Sales Invoice", current, period_end, company)
		purchase_total = get_total("Purchase Invoice", current, period_end, company)

		label_prefix = range_type[0].upper()  
		short_label = f"{label_prefix}{index}"
		real_range = f"{current} to {period_end}"

		data.append([short_label, real_range, sales_total, purchase_total])

		index += 1
		current = period_end + relativedelta(days=1)

	return columns, data

def get_columns():
	return [
        {"label": "Period", "fieldname": "period", "fieldtype": "Data", "width": 100},
        {"label": "Date Range", "fieldname": "date_range", "fieldtype": "Data", "width": 200},
        {"label": "Sales Total", "fieldname": "sales_total", "fieldtype": "Currency", "width": 150},
        {"label": "Purchase Total", "fieldname": "purchase_total", "fieldtype": "Currency", "width": 150},
    ]

def get_period_end(start_date, range_type):
	if range_type == "Weekly":
		return start_date + relativedelta(days=6)
	elif range_type == "Monthly":
		return start_date + relativedelta(months=1) - relativedelta(days=1)
	elif range_type == "Quarterly":
		return start_date + relativedelta(months=3) - relativedelta(days=1)
	elif range_type == "Yearly":
		return start_date + relativedelta(years=1) - relativedelta(days=1)
	return start_date

def get_total(doctype, start_date, end_date, company):
	total = frappe.db.sql("""
        SELECT SUM(grand_total) 
        FROM `tab{doctype}`
        WHERE docstatus = 1
          AND posting_date BETWEEN %s AND %s
          AND company = %s
    """.format(doctype=doctype), (start_date, end_date, company))[0][0]

	return total or 0.0

