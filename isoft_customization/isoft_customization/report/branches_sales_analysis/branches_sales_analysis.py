import frappe
from frappe.utils import getdate
from collections import defaultdict
from dateutil.relativedelta import relativedelta
from datetime import timedelta

def execute(filters=None):
	columns = []
	data = []

	# "branch" is a site Custom Field (woocommerceconnector fixtures), absent on fresh sites
	if not filters or not frappe.get_meta("Sales Invoice").has_field("branch"):
		return columns, data

	from_date = getdate(filters.get("from_date"))
	to_date = getdate(filters.get("to_date"))
	range_type = filters.get("range")
	company = filters.get("company")

	branches = frappe.get_all("Sales Invoice", 
		filters={"company": company, "docstatus": 1, "posting_date": ["between", [from_date, to_date]]}, 
        distinct=True, 
        fields=["branch"], 
        order_by="branch")

	branch_names = [b["branch"] for b in branches if b["branch"]]

    # Define columns
	columns.append({"label": "Period", "fieldname": "period", "fieldtype": "Data", "width": 100})
	columns.append({"label": "Date", "fieldname": "real_date", "fieldtype": "Date", "width": 100})
	for branch in branch_names:
		columns.append({
            "label": branch,
            "fieldname": branch.lower().replace(" ", "_"),
            "fieldtype": "Currency",
            "width": 120
        })

    # Get sales data
	si_entries = frappe.db.get_all(
        "Sales Invoice",
        filters={
            "company": company,
            "docstatus": 1,
            "posting_date": ["between", [from_date, to_date]]
        },
        fields=["branch", "grand_total", "posting_date"]
    )

    # Group by period
	period_map = defaultdict(lambda: defaultdict(float))
	period_dates = {}

	current = from_date
	index = 1
	while current <= to_date:
		if range_type == "Weekly":
			end = current + timedelta(days=6)
			period_label = f"W{index}"
		elif range_type == "Monthly":
			end = current + relativedelta(months=1) - timedelta(days=1)
			period_label = f"M{index}"
		elif range_type == "Quarterly":
			end = current + relativedelta(months=3) - timedelta(days=1)
			period_label = f"Q{index}"
		elif range_type == "Yearly":
			end = current + relativedelta(years=1) - timedelta(days=1)
			period_label = f"Y{index}"
		else:
			break

		period_dates[period_label] = current
		for entry in si_entries:
			posting_date = entry["posting_date"]
			if current <= posting_date <= end:
				branch = entry["branch"]
				if branch:
					period_map[period_label][branch] += float(entry["grand_total"])

		current = end + timedelta(days=1)
		index += 1

    # Build rows
	for period, date in period_dates.items():
		row = {
            "period": period,
            "real_date": date
        }
		for branch in branch_names:
			row[branch.lower().replace(" ", "_")] = period_map[period].get(branch, 0)
		data.append(row)

	return columns, data
