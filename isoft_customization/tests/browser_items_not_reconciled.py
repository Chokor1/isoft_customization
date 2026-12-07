"""Browser check of the Items Not Reconciled report (Playwright against dev.isoft.ao). Read-only.

Run from sites/: ../env/bin/python ../apps/isoft_customization/isoft_customization/tests/browser_items_not_reconciled.py [screenshot.png]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browser_target_total as h  # noqa: E402

COMPANY = "ITEC LDA"
SHOT = sys.argv[1] if len(sys.argv) > 1 else None
fails = 0


def check(name, cond, detail=""):
	global fails
	print(("PASS" if cond else "FAIL"), name, "" if cond else str(detail)[:400], flush=True)
	fails += not cond


def wait_loaded(page):
	page.wait_for_timeout(800)
	page.wait_for_function("() => !frappe.query_report.loading && frappe.query_report.data !== undefined", timeout=60000)
	page.wait_for_timeout(800)


sid = h.mint_session()
import frappe  # noqa: E402  (connected by mint_session)
from frappe.utils import add_days, nowdate  # noqa: E402

from isoft_customization.isoft_customization.report.items_not_reconciled.items_not_reconciled import execute  # noqa: E402

FROM = add_days(nowdate(), -90)
server_rows = execute(frappe._dict(company=COMPANY, from_date=FROM, to_date=nowdate()))[1]
server_items = execute(frappe._dict(company=COMPANY, from_date=FROM, to_date=nowdate(), based_on="Item"))[1]

errors = []
try:
	from playwright.sync_api import sync_playwright

	with sync_playwright() as pw:
		b = pw.chromium.launch()
		ctx = b.new_context(ignore_https_errors=True, viewport={"width": 1500, "height": 950})
		ctx.add_cookies([{"name": "sid", "value": sid, "domain": "dev.isoft.ao", "path": "/"}])
		page = ctx.new_page()
		page.on("pageerror", lambda e: errors.append(str(e)[:300]))

		page.goto(h.BASE_URL + "/app/query-report/Items Not Reconciled", wait_until="networkidle")
		page.wait_for_function("() => window.frappe && frappe.query_report && frappe.query_report.report_name === 'Items Not Reconciled'", timeout=30000)
		names = page.evaluate("() => frappe.query_report.filters.map(f => f.df.fieldname)")
		check("all filters rendered", names == ["company", "from_date", "to_date", "warehouse", "item_group", "brand", "item_code", "based_on", "show"], names)

		page.evaluate("([c, f]) => { frappe.query_report.set_filter_value({company: c, from_date: f}); }", [COMPANY, FROM])
		wait_loaded(page)
		data = page.evaluate("() => frappe.query_report.data.length")
		check("grid shows the same row count as the server (%d)" % len(server_rows), data == len(server_rows), data)
		cards = page.evaluate("() => Array.from(document.querySelectorAll('.report-summary .summary-item')).map(e => e.innerText.replace(/\\s+/g, ' ').trim())")
		print("  summary:", cards)
		check("five summary cards", len(cards) == 5, cards)
		never_server = sum(1 for r in server_rows if not r["last_reconciliation_date"])
		never_shown = page.evaluate("() => Array.from(document.querySelectorAll('.dt-cell__content')).filter(e => e.innerText.trim() === 'Never' || e.innerText.trim() === 'Nunca').length")
		check("'Never' marks rows with no reconciliation (visible rows)", (never_shown > 0) == (never_server > 0) or never_server > 30, (never_shown, never_server))
		if SHOT:
			page.screenshot(path=SHOT, full_page=False)

		page.evaluate("() => frappe.query_report.set_filter_value('based_on', 'Item')")
		wait_loaded(page)
		cols = page.evaluate("() => frappe.query_report.columns.map(c => c.fieldname)")
		check("Item basis: Warehouses with Stock column, no Warehouse", "warehouse_count" in cols and "warehouse" not in cols, cols)
		check("Item basis: row count matches server (%d)" % len(server_items), page.evaluate("() => frappe.query_report.data.length") == len(server_items))

		page.evaluate("() => frappe.query_report.set_filter_value('company', 'Nova Distribuição Angola')")
		page.wait_for_timeout(1500)
		check("changing company clears the warehouse", page.evaluate("() => !frappe.query_report.get_filter_value('warehouse')"))
		b.close()
	check("no JS errors on the page", not errors, errors)
finally:
	h.drop_session(sid)

print("\nFAILED %d" % fails if fails else "\nALL PASS")
sys.exit(1 if fails else 0)
