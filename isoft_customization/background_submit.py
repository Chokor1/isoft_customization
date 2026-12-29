"""Submit or cancel documents with many child rows from a background worker.

The desk runs ``doc.submit()`` inside the HTTP request that the Submit button
fires (frappe.desk.form.save.savedocs). A Purchase Invoice with thousands of
rows needs far longer than the web tier allows: gunicorn ``-t`` and nginx
``proxy_read_timeout`` are both 120 s on a stock bench. At the limit gunicorn
kills the worker, MariaDB rolls the open transaction back, and the browser is
left with a frozen form and a Draft document. The same code finishes from
``bench console`` because the console has no request timeout.

ERPNext solves this for Stock Reconciliation by routing large documents through
``Document.queue_action`` (>100 rows). This module generalises that pattern so
any DocType can adopt it through an ``override_doctype_class`` entry::

    class IsoftPurchaseInvoice(BackgroundSubmitMixin, PurchaseInvoice):
        pass

Behaviour
---------
* Only interactive HTTP requests are affected. ``bench console``, data import,
  patches, tests and REST ``PUT`` calls keep their synchronous behaviour, so an
  administrator's existing console workflow still works unchanged.
* Threshold: ``background_submit_min_rows`` in site_config.json (default 200).
  A document whose ``items`` table has MORE rows than this is queued. Set it to
  0 to switch the feature off for a site.
* The job runs on the ``long`` queue with its own timeout (JOB_TIMEOUT). While
  it is queued the document carries a Frappe file lock; the form script
  ``public/js/background_submit_form.js`` reads the ``__onload`` flag set here and
  hides Submit / Cancel until the job has landed. On success the worker's save
  publishes ``doc_update`` and the open form reloads by itself. On failure
  ``frappe.model.document.execute_action`` rolls back, adds an "Action Failed"
  comment with the error, and the document keeps its previous docstatus.
* Locks older than STALE_LOCK_SECONDS are treated as orphaned (the job never
  reached a worker: workers down, Redis flushed) and are cleared before
  re-queueing, instead of Frappe's stock behaviour of refusing forever with
  "This document is currently queued for execution".

Requires a ``bench worker --queue long`` process on the site's bench. When no
worker is registered for that queue in Redis the document is processed in the
foreground instead (with a warning), because a job nobody will ever pick up is
worse than a slow request. A lock that has outlived STALE_LOCK_SECONDS is
reported to the form as stale so Submit / Cancel come back and a second click
re-queues (or runs inline) after clearing it.
"""
from __future__ import unicode_literals

import os
import time

import frappe
from frappe import _
from frappe.utils import file_lock

DEFAULT_MIN_ROWS = 200
CONF_KEY = "background_submit_min_rows"
QUEUE = "long"
# Seconds one document may take on the worker. Generous on purpose: a 5000 row
# invoice with update_stock posts thousands of GL and stock ledger rows.
JOB_TIMEOUT = 4 * 60 * 60
# execute_action deletes the lock as its first step, so a lock this old means the
# job never started. Matches frappe.utils.file_lock.check_lock's own timeout.
STALE_LOCK_SECONDS = 600

ONLOAD_FLAG = "isoft_background_queued"
STALE_FLAG = "isoft_background_stale_minutes"
JOB_FLAG = "isoft_background_job"
EXECUTE_ACTION = "frappe.model.document.execute_action"

ACTION_LABELS = {
	"submit": "submission",
	"cancel": "cancellation",
}


def get_min_rows():
	value = frappe.conf.get(CONF_KEY)
	if value is None:
		return DEFAULT_MIN_ROWS
	try:
		return int(value)
	except (TypeError, ValueError):
		return DEFAULT_MIN_ROWS


def is_interactive_request():
	"""True for a real desk / API call, False for console, import, patch, test, worker."""
	if not getattr(frappe.local, "request", None):
		return False
	flags = frappe.flags
	return not (
		flags.in_import
		or flags.in_test
		or flags.in_patch
		or flags.in_migrate
		or flags.in_install
	)


def lock_age(doc):
	"""Seconds since the document's queue lock was created, or None when unlocked."""
	if not doc.creation:
		# Unsaved document (new form, mapper output such as Purchase Receipt ->
		# Purchase Invoice): get_signature() would hash None. Nothing can be queued.
		return None
	path = file_lock.get_lock_path(doc.get_signature())
	try:
		return time.time() - os.path.getmtime(path)
	except OSError:
		return None


def is_queued(doc):
	"""Lock present and young enough that a worker may still pick the job up."""
	age = lock_age(doc)
	return age is not None and age <= STALE_LOCK_SECONDS


def stale_minutes(doc):
	"""Minutes a lock has outlived STALE_LOCK_SECONDS, or 0 when not stale."""
	age = lock_age(doc)
	if age is None or age <= STALE_LOCK_SECONDS:
		return 0
	return int(age // 60)


def worker_available(queue=QUEUE):
	"""True when at least one RQ worker registered in Redis listens on ``queue``."""
	try:
		from rq import Worker
		from frappe.utils.background_jobs import get_redis_conn

		return any(queue in w.queue_names() for w in Worker.all(connection=get_redis_conn()))
	except Exception:
		return False


def _minutes_since(utc_dt):
	if not utc_dt:
		return 0
	import datetime

	return max(0, int((datetime.datetime.utcnow() - utc_dt).total_seconds() // 60))


def _job_target(job):
	"""(doctype, name, action) of a queued execute_action job for this site, else None."""
	kw = getattr(job, "kwargs", None) or {}
	if kw.get("site") != frappe.local.site or kw.get("method") != EXECUTE_ACTION:
		return None
	inner = kw.get("kwargs") or {}
	return inner.get("doctype"), inner.get("name"), (inner.get("action") or "").lstrip("_")


def _describe_job(job):
	target = _job_target(job)
	if target:
		return "{0} {1} ({2})".format(target[0], target[1], _(ACTION_LABELS.get(target[2], target[2])))
	kw = getattr(job, "kwargs", None) or {}
	inner = kw.get("kwargs") or {}
	label = inner.get("job_type") or kw.get("job_name") or kw.get("method") or job.func_name
	site = kw.get("site")
	if site and site != frappe.local.site:
		label = "{0} [{1}]".format(label, site)
	return label


def find_document_job(doc):
	"""Where this document's background job is, read from RQ itself.

	The file lock alone cannot tell: execute_action deletes it the moment a worker
	STARTS the job, and a job waiting behind another long job keeps an old lock
	without being lost. Returns None when no job exists, else a dict with
	``state`` 'running' or 'queued', ``action``, ``minutes`` and, while queued,
	``ahead`` (jobs in front) and ``running`` (what the queue's workers are busy with).
	"""
	try:
		from rq import Worker
		from rq.job import Job
		from frappe.utils.background_jobs import get_redis_conn, get_queue

		conn = get_redis_conn()
		queue = get_queue(QUEUE)
	except Exception:
		return None

	key = (doc.doctype, doc.name)
	running = []
	try:
		workers = [w for w in Worker.all(connection=conn) if QUEUE in w.queue_names()]
	except Exception:
		workers = []
	for worker in workers:
		try:
			job = worker.get_current_job()
		except Exception:
			job = None
		if not job:
			continue
		target = _job_target(job)
		if target and target[:2] == key:
			return {"state": "running", "action": target[2], "minutes": _minutes_since(job.started_at)}
		running.append({"job": _describe_job(job), "minutes": _minutes_since(job.started_at)})

	try:
		job_ids = queue.job_ids
	except Exception:
		job_ids = []
	for position, job_id in enumerate(job_ids):
		try:
			job = Job.fetch(job_id, connection=conn)
		except Exception:
			continue
		target = _job_target(job)
		if target and target[:2] == key:
			return {
				"state": "queued",
				"action": target[2],
				"minutes": _minutes_since(job.enqueued_at),
				"ahead": position,
				"running": running,
			}
	return None


def get_job_status(doc, rows_field="items"):
	"""find_document_job, but only paid for when the document could have a job."""
	if not doc.creation or doc.docstatus == 2:
		return None
	if lock_age(doc) is None and len(doc.get(rows_field) or []) <= max(get_min_rows(), 0):
		return None
	return find_document_job(doc)


def should_run_in_background(doc, rows_field="items"):
	if not is_interactive_request():
		return False
	min_rows = get_min_rows()
	if min_rows <= 0:
		return False
	if not doc.name or not doc.creation or not frappe.db.exists(doc.doctype, doc.name):
		# Never saved: nothing for the worker to load. Fall through to inline.
		return False
	return len(doc.get(rows_field) or []) > min_rows


def clear_stale_lock(doc):
	age = lock_age(doc)
	if age is not None and age > STALE_LOCK_SECONDS and not find_document_job(doc):
		doc.unlock()
		try:
			frappe.logger("isoft_customization").warning(
				"Cleared orphaned background-submit lock on {0} {1} ({2:.0f}s old)".format(
					doc.doctype, doc.name, age
				)
			)
		except Exception:
			# Logging must never block the user's action (the log dir resolves relative
			# to the working directory and is missing outside gunicorn / workers).
			pass
		doc.add_comment(
			"Comment",
			_(
				"A previous background job for this document never started and its lock was cleared automatically."
			),
		)


def refuse_if_job_pending(doc):
	"""A second click while the first job waits or runs would only queue a duplicate."""
	job = find_document_job(doc)
	if not job:
		return
	if job["state"] == "running":
		msg = _("This document's {0} is already running in the background (started {1} minutes ago). The form refreshes when it finishes.").format(
			_(ACTION_LABELS.get(job["action"], job["action"])), job["minutes"]
		)
	else:
		msg = _("This document's {0} is already queued in the background ({1} jobs ahead of it). The form refreshes when it finishes.").format(
			_(ACTION_LABELS.get(job["action"], job["action"])), job["ahead"]
		)
	frappe.throw(msg, title=_("Already in progress"))


def queue_document_action(doc, action, rows_field="items"):
	"""Hand ``action`` ('submit' / 'cancel') to the long queue and tell the user."""
	clear_stale_lock(doc)
	# queue_action resolves 'submit' -> '_submit' so the override is not re-entered
	# on the worker, and raises a friendly error if the document is already queued.
	# enqueue_after_commit: the worker must not pick the job up before this request
	# has committed (the lock comment above, or a failed request that rolls back).
	doc.queue_action(action, queue=QUEUE, timeout=JOB_TIMEOUT, enqueue_after_commit=True)
	# Commit now: that is what hands the job to Redis. A first Submit writes nothing to
	# the database, and the web request only commits when something was written
	# (frappe.app.after_request checks transaction_writes), so without this the job
	# was silently dropped and the lock left behind ("never started" 10 minutes later).
	frappe.db.commit()
	doc.set_onload(ONLOAD_FLAG, True)
	frappe.msgprint(
		_(
			"This document has {0} rows. Its {1} has been queued as a background job and the form will refresh when it finishes. If it fails, the error is added as a comment and the document keeps its current status."
		).format(len(doc.get(rows_field) or []), _(ACTION_LABELS[action])),
		title=_("Queued in background"),
		indicator="orange",
	)


class BackgroundSubmitMixin(object):
	"""Mix in ahead of the ERPNext controller: ``class X(BackgroundSubmitMixin, PurchaseInvoice)``."""

	background_rows_field = "items"

	def onload(self):
		super(BackgroundSubmitMixin, self).onload()
		job = get_job_status(self, self.background_rows_field)
		self.set_onload(JOB_FLAG, job)
		self.set_onload(ONLOAD_FLAG, bool(job) or is_queued(self))
		# A lock past its age limit is only "stale" when RQ has no job for it.
		self.set_onload(STALE_FLAG, 0 if job else stale_minutes(self))

	def _wants_background(self):
		if not should_run_in_background(self, self.background_rows_field):
			return False
		refuse_if_job_pending(self)
		if worker_available():
			return True
		# Queueing now would strand the document behind a lock nobody clears.
		clear_stale_lock(self)
		frappe.msgprint(
			_(
				"No background worker is listening on the '{0}' queue, so this large document is being processed in the foreground. Ask the administrator to start the workers."
			).format(QUEUE),
			title=_("Background worker unavailable"),
			indicator="orange",
		)
		return False

	def submit(self):
		if self._wants_background():
			queue_document_action(self, "submit", self.background_rows_field)
			# savedocs flips docstatus to 1 on this in-memory copy before calling
			# submit(). The database still says Draft, and that is what the browser
			# must show until the worker has actually posted the document.
			self.docstatus = 0
		else:
			self._submit()

	def cancel(self):
		if self._wants_background():
			queue_document_action(self, "cancel", self.background_rows_field)
		else:
			self._cancel()
