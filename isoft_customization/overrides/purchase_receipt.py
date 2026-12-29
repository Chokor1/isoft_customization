"""Purchase Receipt with background submit / cancel for large documents.

Registered through ``override_doctype_class`` in hooks.py. All logic lives in
isoft_customization.background_submit; this class only binds it to the
Purchase Receipt controller, like overrides/purchase_invoice.py does for invoices.

Frappe uses only the LAST ``override_doctype_class`` entry per DocType, in the
site's install order. isoft_angola_tax_compliance also overrides Purchase
Receipt (party on valuation-tax GL entries), so we build on its class whenever
that app is on the bench and keep its behaviour. Its code is a pass-through
when the party fields are blank or absent, so this is safe on a site that does
not have the app installed. On a site where that app was installed AFTER
isoft_customization its class wins and large receipts still submit inline.
"""
from __future__ import unicode_literals

try:
	from isoft_angola_tax_compliance.overrides.purchase_receipt import (
		AngolaPurchaseReceipt as _BasePurchaseReceipt,
	)
except ImportError:
	from erpnext.stock.doctype.purchase_receipt.purchase_receipt import (
		PurchaseReceipt as _BasePurchaseReceipt,
	)

from isoft_customization.background_submit import BackgroundSubmitMixin


class IsoftPurchaseReceipt(BackgroundSubmitMixin, _BasePurchaseReceipt):
	pass
