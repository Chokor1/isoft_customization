"""Document Naming Rule whose prefix is a complete series, such as "FT A.YYYY./.#".

Frappe always adds the rule's own number after the prefix. A prefix that already has its
number (the "#") then got two: FT A2026/1 became FT A2026/11. With a "#" in the prefix the
name is the series as written, numbered by its own counter in Naming Series, which starts
again each year. Any other prefix keeps Frappe's behaviour.
"""
import frappe
from frappe.core.doctype.document_naming_rule.document_naming_rule import DocumentNamingRule
from frappe.model.naming import parse_naming_series
from frappe.utils.data import evaluate_filters


class IsoftDocumentNamingRule(DocumentNamingRule):
	def apply(self, doc):
		if "#" not in (self.prefix or ""):
			return super().apply(doc)

		conditions = [(self.document_type, d.field, d.condition, d.value) for d in self.conditions]
		if conditions and not evaluate_filters(doc, conditions):
			return
		doc.name = parse_naming_series(self.prefix, doc=doc)
