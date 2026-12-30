"""Daily clean-up of Scheduled Job Log, which every scheduled job writes to and nothing empties."""
import frappe
from frappe.utils import cint

DEFAULT_DAYS = 90
BATCH = 20000


def clear():
	stored = frappe.db.sql(
		"select value from tabSingles where doctype='Log Settings' and field='clear_scheduled_job_log_after'"
	)
	# Never saved = the default. A saved 0 means keep everything.
	days = cint(stored[0][0]) if stored and stored[0][0] not in (None, "") else DEFAULT_DAYS
	if days <= 0:
		return

	# Small batches, so a busy database is never locked for long. The rest goes tomorrow.
	for _i in range(200):
		frappe.db.sql(
			"delete from `tabScheduled Job Log` where creation < (now() - interval %s day) limit %s", (days, BATCH)
		)
		deleted = frappe.db._cursor.rowcount
		frappe.db.commit()
		if deleted < BATCH:
			break
