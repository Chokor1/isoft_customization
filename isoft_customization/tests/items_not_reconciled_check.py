"""Items Not Reconciled report. Read-only.

Checks the report against sources it does not use: Bin, ERPNext's get_stock_balance and
raw Stock Reconciliation lines, on the company with the most submitted reconciliations.

Run from sites/: ../env/bin/python ../apps/isoft_customization/isoft_customization/tests/items_not_reconciled_check.py dev.isoft.ao ["<company>"]
"""
import random
import sys
import time

import frappe
from frappe.utils import add_days, flt, getdate, nowdate

SITE = sys.argv[1]
frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

from erpnext.stock.utils import get_stock_balance  # noqa: E402
from isoft_customization.isoft_customization.report.items_not_reconciled.items_not_reconciled import execute  # noqa: E402

fails = 0


def check(name, cond, detail=""):
	global fails
	print(("PASS" if cond else "FAIL"), name, "" if cond else str(detail)[:600], flush=True)
	fails += not cond


def run(**kw):
	start = time.time()
	cols, rows, _msg, _chart, summary = execute(frappe._dict(kw))
	return rows, {s["label"]: s["value"] for s in summary}, time.time() - start


def reconciled_pairs(company, from_date, to_date, docstatus=1):
	return {
		(r[0], r[1])
		for r in frappe.db.sql(
			"""select sri.item_code, sri.warehouse from `tabStock Reconciliation Item` sri
			join `tabStock Reconciliation` sr on sr.name = sri.parent
			where sr.docstatus = %s and sr.company = %s and sr.posting_date between %s and %s""",
			(docstatus, company, from_date, to_date),
		)
	}


def stock_items():
	return set(frappe.db.sql_list("select name from tabItem where is_stock_item = 1 and has_variants = 0"))


COMPANY = sys.argv[2] if len(sys.argv) > 2 else frappe.db.sql(
	"select company from `tabStock Reconciliation` where docstatus = 1 group by company order by count(*) desc limit 1"
)[0][0]
TODAY = nowdate()
FROM = add_days(TODAY, -90)  # long enough to hold real reconciliations
print("site", SITE, "| company", COMPANY, "| period", FROM, "->", TODAY)
leaves = set(frappe.db.sql_list("select name from tabWarehouse where company = %s and is_group = 0", COMPANY))
items_ok = stock_items()

# 1. Today, per warehouse: the report must equal Bin's non-zero pairs minus the pairs reconciled this period.
rows, summary, secs = run(company=COMPANY, from_date=FROM, to_date=TODAY)
print("rows", len(rows), "in %.2fs" % secs, "| summary", summary)
check("the period holds reconciliations (else this proves little)", summary["Reconciled in period"] > 0, summary)
got = {(r["item_code"], r["warehouse"]) for r in rows}
bins = {
	(r[0], r[1]): (flt(r[2]), flt(r[3]))
	for r in frappe.db.sql("select item_code, warehouse, actual_qty, stock_value from tabBin")
	if r[1] in leaves and r[0] in items_ok
}
done = reconciled_pairs(COMPANY, FROM, TODAY)
expected = {p for p, (q, v) in bins.items() if q or v} - done
check("today: rows = Bin pairs with stock - reconciled this period", got == expected,
	{"missing": list(expected - got)[:5], "extra": list(got - expected)[:5]})
check("today: no listed pair has a reconciliation in the period", not (got & done), list(got & done)[:5])
qty_bad = [(r["item_code"], r["warehouse"], r["qty"], bins[(r["item_code"], r["warehouse"])][0])
	for r in rows if abs(r["qty"] - bins[(r["item_code"], r["warehouse"])][0]) > 1e-6]
check("today: qty equals Bin.actual_qty", not qty_bad, qty_bad[:5])
val_bad = [(r["item_code"], r["warehouse"], r["stock_value"], bins[(r["item_code"], r["warehouse"])][1])
	for r in rows if abs(r["stock_value"] - bins[(r["item_code"], r["warehouse"])][1]) > 0.01]
check("today: stock value equals Bin.stock_value", not val_bad, val_bad[:5])
check("summary: in scope = reconciled + not reconciled",
	summary["Item / Warehouse pairs in scope"] == summary["Reconciled in period"] + summary["Not reconciled"], summary)
check("summary: not reconciled = rows", summary["Not reconciled"] == len(rows))
check("summary: value not reconciled = sum of rows",
	abs(summary["Stock value not reconciled"] - sum(r["stock_value"] for r in rows)) < 0.01)
check("sorted by stock value, largest first",
	all(abs(a["stock_value"]) >= abs(b["stock_value"]) for a, b in zip(rows, rows[1:])))

# 2. Last reconciliation: always before the period, and really the latest one for the pair.
bad_last = []
for r in rows:
	last = frappe.db.sql(
		"""select sr.posting_date from `tabStock Reconciliation Item` sri join `tabStock Reconciliation` sr on sr.name = sri.parent
		where sr.docstatus = 1 and sri.item_code = %s and sri.warehouse = %s and sr.posting_date <= %s
		order by sr.posting_date desc limit 1""",
		(r["item_code"], r["warehouse"], TODAY),
	)
	want = last[0][0] if last else None
	if want != r["last_reconciliation_date"] or (want and getdate(want) >= getdate(FROM)):
		bad_last.append((r["item_code"], r["warehouse"], r["last_reconciliation_date"], want))
	if (r["days_since"] is None) != (want is None):
		bad_last.append(("days_since", r["item_code"], r["days_since"]))
check("last reconciliation date is the latest, before the period", not bad_last, bad_last[:5])
never = [r for r in rows if not r["last_reconciliation_date"]]
print("  rows never reconciled:", len(never), "| reconciled before:", len(rows) - len(never))

# 3. A real reconciliation: its lines vanish for a period holding it, and come back for the day before.
sr = frappe.db.sql(
	"""select name, posting_date from `tabStock Reconciliation` where docstatus = 1 and company = %s
	order by posting_date desc, posting_time desc limit 1""", COMPANY, as_dict=True)[0]
lines = {(r[0], r[1]) for r in frappe.db.sql("select item_code, warehouse from `tabStock Reconciliation Item` where parent = %s", sr.name)}
day = str(sr.posting_date)
on_day = {(r["item_code"], r["warehouse"]) for r in run(company=COMPANY, from_date=day, to_date=day, show="All Stock Items")[0]}
check("reconciliation %s: its lines are not listed on its own day" % sr.name, not (lines & on_day), list(lines & on_day)[:5])
before = run(company=COMPANY, from_date=add_days(day, -1), to_date=add_days(day, -1), show="All Stock Items")[0]
before_pairs = {(r["item_code"], r["warehouse"]) for r in before}
expected_back = {p for p in lines if p[0] in items_ok} - reconciled_pairs(COMPANY, add_days(day, -1), add_days(day, -1))
missing_back = [p for p in expected_back if p not in before_pairs and frappe.db.exists("Stock Ledger Entry", {"item_code": p[0], "warehouse": p[1], "posting_date": ["<", day], "is_cancelled": 0})]
check("reconciliation %s: its lines with earlier movements are listed for the day before" % sr.name, not missing_back, missing_back[:5])
nb = [r for r in before if (r["item_code"], r["warehouse"]) in lines and r["last_reconciliation"] == sr.name]
check("the day before, Last Reconciliation never points at a later voucher", not nb, nb[:3])

# 4. Cancelled reconciliations do not count.
cancelled = frappe.db.sql(
	"select name, posting_date from `tabStock Reconciliation` where docstatus = 2 and company = %s order by posting_date desc limit 1",
	COMPANY, as_dict=True)
if cancelled:
	c = cancelled[0]
	c_day = str(c.posting_date)
	c_lines = {(r[0], r[1]) for r in frappe.db.sql("select item_code, warehouse from `tabStock Reconciliation Item` where parent = %s", c.name)}
	c_lines -= reconciled_pairs(COMPANY, c_day, c_day)
	c_rows = {(r["item_code"], r["warehouse"]) for r in run(company=COMPANY, from_date=c_day, to_date=c_day, show="All Stock Items")[0]}
	c_expected = {p for p in c_lines if p[0] in items_ok and p[1] in leaves and frappe.db.exists("Stock Ledger Entry", {"item_code": p[0], "warehouse": p[1], "posting_date": ["<=", c_day], "is_cancelled": 0})}
	check("cancelled %s: its lines are still listed" % c.name, c_expected <= c_rows, list(c_expected - c_rows)[:5])
else:
	print("SKIP no cancelled reconciliation in", COMPANY)

# 5. A past To Date: quantities are the stock on that date (ERPNext's get_stock_balance).
past = add_days(FROM, -1)
p_rows, p_summary, p_secs = run(company=COMPANY, from_date=add_days(past, -30), to_date=past)
print("past period rows", len(p_rows), "in %.2fs" % p_secs)
random.seed(7)
sample = random.sample(p_rows, min(40, len(p_rows)))
bad_bal = []
for r in sample:
	want = flt(get_stock_balance(r["item_code"], r["warehouse"], past, "23:59:59"))
	if abs(want - r["qty"]) > 1e-6:
		bad_bal.append((r["item_code"], r["warehouse"], r["qty"], want))
check("past To Date: qty equals get_stock_balance on %d sampled rows" % len(sample), not bad_bal, bad_bal[:5])
p_done = reconciled_pairs(COMPANY, add_days(past, -30), past)
check("past period: no listed pair reconciled in it", not ({(r["item_code"], r["warehouse"]) for r in p_rows} & p_done))

# 6. Item basis: an item is listed when it has stock and no warehouse counted it.
i_rows, i_summary, _ = run(company=COMPANY, from_date=FROM, to_date=TODAY, based_on="Item")
i_got = {r["item_code"] for r in i_rows}
per_item = {}
for (item, wh), (q, v) in bins.items():
	per_item.setdefault(item, [0, 0])
	per_item[item][0] += q
	per_item[item][1] += v
counted_items = {p[0] for p in done if p[1] in leaves}
i_expected = {i for i, (q, v) in per_item.items() if q or v} - counted_items
check("item basis: items with stock minus items counted anywhere", i_got == i_expected,
	{"missing": list(i_expected - i_got)[:5], "extra": list(i_got - i_expected)[:5]})
check("item basis: each item's qty is the sum of its warehouses",
	all(abs(r["qty"] - per_item[r["item_code"]][0]) < 1e-6 for r in i_rows))
check("item basis: summary adds up",
	i_summary["Items in scope"] == i_summary["Reconciled in period"] + i_summary["Not reconciled"], i_summary)

# 7. Filters narrow, never widen.
a_rows = run(company=COMPANY, from_date=FROM, to_date=TODAY, show="All Stock Items")[0]
check("All Stock Items includes every Items With Stock row", got <= {(r["item_code"], r["warehouse"]) for r in a_rows})
zero = [r for r in a_rows if not r["qty"]]
print("  All Stock Items rows", len(a_rows), "of which zero qty", len(zero))

groups = frappe.db.sql("select name, lft, rgt from tabWarehouse where company = %s and is_group = 1 and rgt - lft > 1", COMPANY, as_dict=True)
if groups:
	g = max(groups, key=lambda x: x.rgt - x.lft)
	under = set(frappe.db.sql_list("select name from tabWarehouse where lft >= %s and rgt <= %s and is_group = 0", (g.lft, g.rgt)))
	w_rows = {(r["item_code"], r["warehouse"]) for r in run(company=COMPANY, from_date=FROM, to_date=TODAY, warehouse=g.name)[0]}
	check("warehouse group %s: exactly the rows of its leaf warehouses" % g.name, w_rows == {p for p in got if p[1] in under})
leaf = max(leaves, key=lambda w: sum(p[1] == w for p in got))
l_rows = {(r["item_code"], r["warehouse"]) for r in run(company=COMPANY, from_date=FROM, to_date=TODAY, warehouse=leaf)[0]}
check("warehouse %s: exactly its rows" % leaf, l_rows == {p for p in got if p[1] == leaf})

brand = frappe.db.sql("select i.brand from tabItem i join tabBin b on b.item_code = i.name where i.brand is not null and i.brand != '' and b.actual_qty != 0 group by i.brand order by count(*) desc limit 1")
if brand:
	b = brand[0][0]
	b_rows = run(company=COMPANY, from_date=FROM, to_date=TODAY, brand=b)[0]
	check("brand %s: exactly its rows" % b, {(r["item_code"], r["warehouse"]) for r in b_rows} == {(r["item_code"], r["warehouse"]) for r in rows if r["brand"] == b})

from frappe.utils.nestedset import get_descendants_of  # noqa: E402
parent_groups = [g for g in frappe.db.sql_list("select name from `tabItem Group` where is_group = 1 and parent_item_group is not null and parent_item_group != ''")]
if parent_groups:
	ig = max(parent_groups, key=lambda g: sum(r["item_group"] in set(get_descendants_of("Item Group", g)) for r in rows))
	sub = set(get_descendants_of("Item Group", ig)) | {ig}
	ig_rows = run(company=COMPANY, from_date=FROM, to_date=TODAY, item_group=ig)[0]
	check("item group %s (with sub-groups): exactly its rows" % ig, {(r["item_code"], r["warehouse"]) for r in ig_rows} == {(r["item_code"], r["warehouse"]) for r in rows if r["item_group"] in sub})

if rows:
	one = rows[0]["item_code"]
	o_rows = run(company=COMPANY, from_date=FROM, to_date=TODAY, item_code=one)[0]
	check("item %s: exactly its rows" % one, {(r["item_code"], r["warehouse"]) for r in o_rows} == {(r["item_code"], r["warehouse"]) for r in rows if r["item_code"] == one})

# 8. Validation.
for name, kw in (
	("From after To is refused", dict(company=COMPANY, from_date=TODAY, to_date=FROM if FROM != TODAY else add_days(TODAY, -1))),
	("missing company is refused", dict(from_date=FROM, to_date=TODAY)),
):
	try:
		run(**kw)
		check(name, False, "no error")
	except frappe.ValidationError:
		check(name, True)
other = frappe.db.sql("select name from tabWarehouse where company != %s and is_group = 0 limit 1", COMPANY)
if other:
	try:
		run(company=COMPANY, from_date=FROM, to_date=TODAY, warehouse=other[0][0])
		check("warehouse of another company is refused", False, "no error")
	except frappe.ValidationError:
		check("warehouse of another company is refused", True)

# 9. A year-long period, every company: it must stay fast.
for company in frappe.get_all("Company", pluck="name"):
	r, s, secs = run(company=company, from_date=add_days(TODAY, -365), to_date=TODAY)
	check("%s: one year in %.2fs (< 15s)" % (company, secs), secs < 15)

frappe.db.rollback()
print("\nFAILED %d" % fails if fails else "\nALL PASS")
sys.exit(1 if fails else 0)
