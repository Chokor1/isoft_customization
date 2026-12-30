"""Marks the ledger lines of a clearing journal, so a General Ledger can hide them.

The journals are made by Invoice Outstanding Reconciliation and Item Resumption.
"""
import frappe


def mark_gl_entry(doc, method=None):
	if doc.voucher_type == "Journal Entry" and frappe.db.get_value(
		"Journal Entry", doc.voucher_no, "is_invoice_outstanding_reconciliation"
	):
		doc.is_outstanding_reconciliation = "Yes"
