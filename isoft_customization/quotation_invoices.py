"""One Sales Invoice per Quotation, per Selling Settings.

Selling Settings > "Several Sales Invoices from One Quotation":

* (blank)              -- allowed, as before.
* Ask for Confirmation -- saving an invoice made from a Quotation that already has
                          another invoice opens a confirmation listing those invoices
                          as links (public/js/quotation_invoices.js). The server does
                          not block, so REST and scripts are unaffected.
* Prevent              -- the save is refused with the same list, from the desk,
                          REST or any script.

"Made from a Quotation" means an invoice line whose prevdoc_docname is a Quotation
(the fork maps Quotation -> Sales Invoice directly). Other invoices count when they
are drafts or submitted and not credit notes; cancelled ones and returns never count,
and credit notes are never checked.
"""
from __future__ import unicode_literals

import json

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint, flt, fmt_money, get_link_to_form, now

SETTINGS = "Selling Settings"
FIELD = "isoft_quotation_invoices"
ASK = "Ask for Confirmation"
PREVENT = "Prevent"


def get_custom_fields():
	return {
		SETTINGS: [
			{
				"fieldname": "isoft_quotation_invoices_section",
				"fieldtype": "Section Break",
				"label": "Quotation Invoicing",
				"insert_after": "isoft_no_pricing_rules_from_delivery_note",
			},
			{
				"fieldname": FIELD,
				"fieldtype": "Select",
				"label": "Several Sales Invoices from One Quotation",
				"options": "\n" + ASK + "\n" + PREVENT,
				"description": "When a Quotation already has a Sales Invoice (draft or submitted): "
				"blank = allow; Ask for Confirmation = show the existing invoices and ask before saving; "
				"Prevent = refuse the new invoice.",
				"insert_after": "isoft_quotation_invoices_section",
			},
		]
	}


def setup_custom_fields():
	"""Idempotent; runs from after_migrate."""
	missing = not frappe.db.exists("Custom Field", {"dt": SETTINGS, "fieldname": FIELD})
	create_custom_fields(get_custom_fields(), update=True)
	if missing:
		# Form meta is cached in the browser by DocType.modified.
		frappe.db.set_value("DocType", SETTINGS, "modified", now(), update_modified=False)
		frappe.clear_cache(doctype=SETTINGS)


def mode():
	if not frappe.get_meta(SETTINGS).has_field(FIELD):
		return ""
	return frappe.db.get_single_value(SETTINGS, FIELD) or ""


def boot_session(bootinfo):
	bootinfo[FIELD] = mode()


def quotations_of(doc):
	names = {d.prevdoc_docname for d in doc.get("items") or [] if d.get("prevdoc_docname")}
	if not names:
		return []
	return frappe.get_all("Quotation", {"name": ["in", list(names)]}, pluck="name")


def existing_invoices(quotations, exclude=None):
	"""Other live invoices made from these quotations, oldest first."""
	if not quotations:
		return []
	return frappe.db.sql("""
		select distinct si.name, si.docstatus, si.posting_date, si.grand_total, si.currency,
			sii.prevdoc_docname quotation
		from `tabSales Invoice Item` sii
		join `tabSales Invoice` si on si.name = sii.parent
		where sii.prevdoc_docname in %(q)s and sii.parenttype = 'Sales Invoice'
			and si.docstatus < 2 and si.is_return = 0 and si.name != %(exclude)s
		order by si.creation
	""", {"q": quotations, "exclude": exclude or ""}, as_dict=True)


@frappe.whitelist()
def get_existing_invoices(quotations, current=None):
	"""For the desk confirmation. Returns what the user may read only."""
	if isinstance(quotations, str):
		quotations = json.loads(quotations)
	if not frappe.has_permission("Sales Invoice", "read"):
		return []
	rows = existing_invoices([q for q in quotations or [] if q], current)
	for r in rows:
		r.status = _("Draft") if r.docstatus == 0 else _("Submitted")
		r.amount = fmt_money(r.grand_total, currency=r.currency)
	return rows


def validate(doc, method=None):
	"""Sales Invoice validate: refuse a second invoice for a Quotation in Prevent mode."""
	if cint(doc.get("is_return")) or doc.docstatus == 2 or mode() != PREVENT:
		return
	rows = existing_invoices(quotations_of(doc), doc.name if not doc.is_new() else None)
	if rows:
		frappe.throw(
			_("This Quotation already has a Sales Invoice, and Selling Settings allow only one:")
			+ "<br>" + "<br>".join(describe(r) for r in rows),
			title=_("Quotation already invoiced"),
		)


def describe(r):
	status = _("Draft") if r.docstatus == 0 else _("Submitted")
	return _("{0} ({1}, {2}) from Quotation {3}").format(
		get_link_to_form("Sales Invoice", r.name), status,
		fmt_money(r.grand_total, currency=r.currency), get_link_to_form("Quotation", r.quotation))


# ---- Create > Sales Invoice on the Quotation ----


@frappe.whitelist()
def make_sales_invoice(source_name, target_doc=None):
	"""ERPNext's Quotation -> Sales Invoice, plus the link back to the quotation.

	Also answers the old path erpnext.selling.doctype.quotation.quotation.make_sales_invoice
	(override_whitelisted_methods), which tills and scripts call.
	"""
	from erpnext.selling.doctype.quotation.quotation import _make_customer
	from frappe.model.mapper import get_mapped_doc

	customer = _make_customer(source_name)

	def set_missing_values(source, target):
		if customer:
			target.customer = customer.name
			target.customer_name = customer.customer_name
		target.run_method("set_missing_values")
		target.run_method("calculate_taxes_and_totals")

	def update_item(source, target, source_parent):
		target.cost_center = None
		target.stock_qty = flt(source.qty) * flt(source.conversion_factor)

	invoice = get_mapped_doc(
		"Quotation",
		source_name,
		{
			"Quotation": {"doctype": "Sales Invoice", "validation": {"docstatus": ["=", 1]}},
			"Quotation Item": {
				"doctype": "Sales Invoice Item",
				"field_map": {"parent": "prevdoc_docname"},
				"postprocess": update_item,
				"condition": lambda row: flt(row.qty) > 0,
			},
			"Sales Taxes and Charges": {"doctype": "Sales Taxes and Charges", "add_if_empty": True},
			"Sales Team": {"doctype": "Sales Team", "add_if_empty": True},
			"Payment Schedule": {"doctype": "Payment Schedule", "add_if_empty": True},
		},
		target_doc,
		set_missing_values,
	)
	invoice.set_onload("ignore_price_list", True)
	return invoice


def update_quotation_status(doc, method=None):
	"""Sales Invoice on_submit / on_cancel: Partially Invoiced, Invoiced, or back to Open."""
	for name in {row.get("prevdoc_docname") for row in doc.get("items")} - {None, ""}:
		quotation = frappe.get_doc("Quotation", name)
		if quotation.docstatus == 2:
			frappe.throw(_("Quotation {0} is cancelled").format(name))
		quotation.set_status(update=True)
