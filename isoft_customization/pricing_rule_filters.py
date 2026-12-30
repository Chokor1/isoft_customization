"""Pricing Rules that must not apply.

* A rule for one customer group, territory or supplier group, while the document has none
  yet. ERPNext then takes the rules of every group, and stops with "Multiple Price Rules
  exists with same criteria".
* A selling rule on the total of a purchase, or a buying rule on the total of a sale.
"""
import frappe
from frappe.model.document import Document

from isoft_customization.patching import wrap

GROUPS = ("Customer Group", "Territory", "Supplier Group")
SELLING = ("Opportunity", "Quotation", "Sales Order", "Delivery Note", "Sales Invoice")
BUYING = ("Material Request", "Supplier Quotation", "Purchase Order", "Purchase Receipt", "Purchase Invoice")


def _get_tree_conditions(original, args, parenttype, table, allow_blank=True):
	condition = original(args, parenttype, table, allow_blank)
	if not condition and parenttype in GROUPS:
		return "ifnull({0}.{1}, '') = ''".format(table, frappe.scrub(parenttype))
	return condition


def _get_other_conditions(original, conditions, values, args):
	conditions = original(conditions, values, args)
	# Only rules on the document's total are looked up with the document itself.
	if isinstance(args, Document):
		selling = args.doctype in SELLING or (args.doctype not in BUYING and args.get("customer"))
		conditions += " and `tabPricing Rule`.{0} = 1".format("selling" if selling else "buying")
	return conditions


def apply(*args, **kwargs):
	from erpnext.accounts.doctype.pricing_rule import utils

	wrap(utils, "_get_tree_conditions", _get_tree_conditions)
	wrap(utils, "get_other_conditions", _get_other_conditions)
