# Copyright (c) 2026, Isoft and Contributors
# MIT License. See license.txt

"""PDFs embed the site's own images instead of downloading them.

wkhtmltopdf builds a PDF by downloading every image from the site's public
address. A server that cannot reach its own address (safari-erp.isoft.ao: the
PDF requests never reached the site) produced PDFs without the letter head or
any other image. Here the site's own <img> files (/files/... and
/private/files/...) are read from disk and put in the HTML as data URIs before
wkhtmltopdf runs, so nothing has to be downloaded.

Private files are embedded only when the current user may read them, with the
same check as a normal private-file download (File.is_downloadable). Otherwise
the URL is left as it was, as are external images and anything that cannot be
read. Stylesheets are left alone: their url() references only work from their
original address.

Installed by wrapping frappe.utils.pdf.scrub_urls, which get_pdf calls on every
PDF, when this module is imported. The whitelisted PDF endpoints below
(override_whitelisted_methods in hooks.py) import it and then run core's
function unchanged.
"""

from __future__ import unicode_literals

import base64
import mimetypes
import os
import re

import frappe
from six.moves.urllib.parse import unquote, urlparse

import frappe.utils.pdf as frappe_pdf
from frappe.utils import print_format as core_print_format

#: Largest file embedded (bytes); bigger images keep their URL.
MAX_BYTES = 5 * 1024 * 1024

IMG_SRC = re.compile(r"""(<img\b[^>]*?\bsrc\s*=\s*)(["'])(.*?)\2""", re.IGNORECASE | re.DOTALL)


def _own_hosts():
	hosts = {(frappe.local.site or "").lower()}
	for key in ("host_name", "hostname"):
		value = frappe.local.conf.get(key)
		if value:
			hosts.add((urlparse(value).hostname or value).lower())
	try:
		hosts.add((urlparse(frappe.utils.get_url()).hostname or "").lower())
	except Exception:
		pass
	hosts.discard("")
	return hosts


def _local_path(src, hosts):
	"""(file_url, absolute path, is_private) for an image of this site, else None."""
	if src.startswith("data:"):
		return None
	parsed = urlparse(src)
	if parsed.scheme and parsed.scheme not in ("http", "https"):
		return None
	if parsed.netloc and (parsed.hostname or "").lower() not in hosts:
		return None
	path = unquote(parsed.path or "")
	if path.startswith("/private/files/"):
		rel, private = path[len("/private/files/"):], True
	elif path.startswith("/files/"):
		rel, private = path[len("/files/"):], False
	else:
		return None
	if not rel or ".." in rel.split("/"):
		return None
	base = frappe.get_site_path("private" if private else "public", "files")
	full = os.path.realpath(os.path.join(base, rel))
	if not full.startswith(os.path.realpath(base) + os.sep):
		return None
	return path, full, private


def _may_read_private(file_url):
	for name in frappe.get_all("File", filters={"file_url": file_url}, pluck="name"):
		try:
			if frappe.get_doc("File", name).is_downloadable():
				return True
		except Exception:
			continue
	return False


def inline_local_images(html):
	if not html or "<img" not in html.lower():
		return html
	hosts = _own_hosts()
	cache = {}

	def data_uri(src):
		if src in cache:
			return cache[src]
		uri = None
		try:
			found = _local_path(src, hosts)
			if found:
				file_url, full, private = found
				if os.path.isfile(full) and os.path.getsize(full) <= MAX_BYTES and (
					not private or _may_read_private(file_url)
				):
					mime = mimetypes.guess_type(full)[0] or "application/octet-stream"
					if mime.startswith("image/"):
						with open(full, "rb") as f:
							uri = "data:%s;base64,%s" % (mime, base64.b64encode(f.read()).decode("ascii"))
		except Exception:
			uri = None
		cache[src] = uri
		return uri

	def replace(match):
		uri = data_uri(match.group(3))
		return match.group(1) + match.group(2) + uri + match.group(2) if uri else match.group(0)

	return IMG_SRC.sub(replace, html)


def _install():
	current = frappe_pdf.scrub_urls
	if getattr(current, "_isoft_inline_images", False):
		return

	def scrub_urls(html):
		return current(inline_local_images(html))

	scrub_urls._isoft_inline_images = True
	frappe_pdf.scrub_urls = scrub_urls


_install()


# --- whitelisted PDF endpoints: import this module (installs the above), then run core ---


@frappe.whitelist(allow_guest=True)
def download_pdf(doctype, name, format=None, doc=None, no_letterhead=0):
	return core_print_format.download_pdf(doctype, name, format=format, doc=doc, no_letterhead=no_letterhead)


@frappe.whitelist()
def download_multi_pdf(doctype, name, format=None, no_letterhead=False, options=None):
	return core_print_format.download_multi_pdf(
		doctype, name, format=format, no_letterhead=no_letterhead, options=options
	)


@frappe.whitelist()
def report_to_pdf(html, orientation="Landscape"):
	return core_print_format.report_to_pdf(html, orientation=orientation)
