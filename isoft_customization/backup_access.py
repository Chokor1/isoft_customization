"""The role "Backup Access" may download backups, like a System Manager."""
import frappe
from frappe import _

from isoft_customization.patching import wrap

ROLES = ("System Manager", "Backup Access", "Administrator")


def _download_backup(original, path):
	from frappe.core.doctype.access_log.access_log import make_access_log
	from frappe.utils.response import send_private_file
	from werkzeug.exceptions import Forbidden

	try:
		frappe.only_for(ROLES)
	except frappe.PermissionError:
		raise Forbidden(
			_("You need to be logged in and have System Manager Role to be able to access backups.")
		)
	make_access_log(report_name="Backup")
	return send_private_file(path)


def apply(*args, **kwargs):
	from frappe.utils import response

	wrap(response, "download_backup", _download_backup)
