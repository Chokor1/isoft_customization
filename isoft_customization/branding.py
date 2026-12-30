"""ISOFT branding defaults for a site that has this app.

Frappe falls back to its own favicon, and ERPNext's `website_context` hook to
ERPNext's, whenever Website Settings has none. This puts the ISOFT icon in that
slot instead, for the desk, the login page and the website alike. An icon chosen
in Website Settings still wins.
"""
import frappe

FAVICON = "/assets/isoft_customization/images/isoft-favicon.ico"
ERPNEXT_LOGO = "/assets/erpnext/images/erpnext-logo.svg"
FRAPPE_LOGO = "/assets/frappe/images/frappe-framework-logo.svg"
LOGO = "/assets/isoft_customization/images/isoft-erp-logo.svg"


def update_website_context(context):
	out = {}
	favicon = frappe.db.get_single_value("Website Settings", "favicon")
	if not favicon or favicon == "attach_files:":
		out["favicon"] = FAVICON
	# Shown while the desk loads. A splash image chosen in Website Settings still wins.
	if context.get("splash_image") == ERPNEXT_LOGO:
		out["splash_image"] = LOGO
	return out or None


def boot_session(bootinfo):
	"""Desk navbar logo. A logo chosen in Navbar Settings still wins."""
	if bootinfo.get("app_logo_url") in (ERPNEXT_LOGO, FRAPPE_LOGO):
		bootinfo.app_logo_url = LOGO
