"""Sales Analytics with a Branch view, and this year up to today as default dates.

Everything else is ERPNext's own report, in company currency. The version inside core
added up invoice currency amounts, so 100 USD counted as 100 Kwanza.
"""
import frappe

from erpnext.selling.report.sales_analytics.sales_analytics import Analytics


def execute(filters=None):
	return BranchAnalytics(filters).run()


class BranchAnalytics(Analytics):
	def get_data(self):
		if self.filters.tree_type != "Branch":
			return super().get_data()
		self.get_sales_transactions_based_on_branch()
		self.get_rows()

	def get_sales_transactions_based_on_branch(self):
		value_field = "base_net_total" if self.filters["value_quantity"] == "Value" else "total_qty"
		self.entity_names = {}
		self.entries = frappe.get_all(
			self.filters.doc_type,
			fields=["branch as entity", value_field + " as value_field", self.date_field],
			filters={
				"docstatus": 1,
				"company": self.filters.company,
				"branch": ["!=", ""],
				self.date_field: ("between", [self.filters.from_date, self.filters.to_date]),
			},
		)
