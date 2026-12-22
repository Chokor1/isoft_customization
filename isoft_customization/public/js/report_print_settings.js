// Report Print / PDF: the dialog's choices stayed for the rest of the page session.
//
// Core frappe.ui.get_print_settings (form/print_utils.js) does
// `$.extend(locals[":Print Settings"]["Print Settings"], dialog values)`, so it
// writes every choice into the browser's one shared Print Settings object. An
// unticked "Pick Columns" sends no `columns` value at all (empty values are
// skipped), so a column list picked once was never cleared. query_report.js
// prints the generic table whenever `columns` is set, so after one
// Pick Columns every later print or PDF of any report (General Ledger's
// "Statement of Accounts" included) came out as the plain table until a
// browser refresh.
//
// Fix: keep core's dialog, but give the caller its own copy of the values, put
// the shared object back as it was, and drop `columns` unless Pick Columns is
// ticked on this print.
(function () {
	if (!frappe.ui.get_print_settings || frappe.ui.get_print_settings.__isoft_no_sticky) return;
	const core_get_print_settings = frappe.ui.get_print_settings;

	frappe.ui.get_print_settings = function (pdf, callback, letter_head, pick_columns) {
		// Core pre-selects only the report's or the default company's letter head. When
		// neither names one, use the Letter Head ticked "Is Default" (stored as the
		// letter_head default); without it the dialog sent no letter head at all.
		if (!letter_head) {
			const company = frappe.defaults.get_default("company");
			const company_doc = company && locals[":Company"] && locals[":Company"][company];
			if (!(company_doc && company_doc.default_letter_head)) {
				const site_default = frappe.defaults.get_default("letter_head");
				if (site_default && frappe.boot.letter_heads && frappe.boot.letter_heads[site_default]) {
					letter_head = site_default;
				}
			}
		}
		const shared = locals[":Print Settings"] && locals[":Print Settings"]["Print Settings"];
		const before = shared ? Object.assign({}, shared) : null;

		return core_get_print_settings.call(this, pdf, function (data) {
			const settings = Object.assign({}, data);
			if (shared && before) {
				Object.keys(shared).forEach((key) => delete shared[key]);
				Object.assign(shared, before);
			}
			if (!settings.pick_columns) delete settings.columns;
			return callback(settings);
		}, letter_head, pick_columns);
	};
	frappe.ui.get_print_settings.__isoft_no_sticky = true;
})();

// Report letter head in Print and PDF.
//
// PDF: core posts the report HTML to the server, where wkhtmltopdf downloads the
// letter head images itself. On a server that cannot reach its own public
// address (safari-erp.isoft.ao: the PDF requests never reached the site), the
// PDF came out with no letter head. The browser already has access to those
// files, so the site's own images (/files, /private/files) are embedded in the
// HTML as data URIs before it is sent. If an image cannot be read, its URL is
// left as it was.
//
// Print: with "Repeat Header and Footer" on, core shows the letter head footer
// only in PDFs, so the browser print showed the header alone. The footer is now
// added after the report.
(function () {
	if (!frappe.render_pdf || frappe.render_pdf.__isoft_inline_images) return;

	const IMG_SRC = /(<img\b[^>]*?\bsrc\s*=\s*)(["'])([^"']+)\2/gi;

	function own_file_url(src) {
		try {
			const url = new URL(src, window.location.origin);
			if (url.origin !== window.location.origin) return null;
			return /^\/(private\/)?files\//.test(decodeURIComponent(url.pathname)) ? url.href : null;
		} catch (e) {
			return null;
		}
	}

	function as_data_uri(url) {
		return fetch(url, { credentials: "same-origin" })
			.then((r) => (r.ok ? r.blob() : null))
			.then((blob) => blob && new Promise((resolve) => {
				const reader = new FileReader();
				reader.onload = () => resolve(reader.result);
				reader.onerror = () => resolve(null);
				reader.readAsDataURL(blob);
			}))
			.catch(() => null);
	}

	function inline_own_images(html) {
		const wanted = {};
		String(html).replace(IMG_SRC, (m, pre, quote, src) => {
			const url = own_file_url(src);
			if (url) wanted[src] = url;
			return m;
		});
		const sources = Object.keys(wanted);
		if (!sources.length) return Promise.resolve(html);
		return Promise.all(sources.map((src) => as_data_uri(wanted[src]))).then((uris) => {
			const map = {};
			sources.forEach((src, i) => { if (uris[i]) map[src] = uris[i]; });
			return String(html).replace(IMG_SRC, (m, pre, quote, src) => (map[src] ? pre + quote + map[src] + quote : m));
		});
	}

	const core_render_pdf = frappe.render_pdf;
	frappe.render_pdf = function (html, opts) {
		const self = this;
		return inline_own_images(html).then((inlined) => core_render_pdf.call(self, inlined, opts));
	};
	frappe.render_pdf.__isoft_inline_images = true;

	const core_render_grid = frappe.render_grid;
	if (core_render_grid) {
		frappe.render_grid = function (opts) {
			const settings = opts && opts.print_settings;
			const letter_head = settings && settings.letter_head;
			if (letter_head && letter_head.footer && settings.repeat_header_footer && !opts.content && !opts.grid) {
				// same landscape rule as core, which runs it before rendering the content
				if (settings.orientation && settings.orientation.toLowerCase() === "landscape") opts.landscape = true;
				if (opts.landscape == null) opts.landscape = !!(opts.columns && opts.columns.length > 10);
				opts.content = frappe.render_template(opts.template || "print_grid", opts)
					+ '<div class="letter-head-footer" style="margin-top: 15px;">' + letter_head.footer + "</div>";
			}
			return core_render_grid.apply(this, arguments);
		};
	}
})();

// Pick Columns keeps a report's own print design when its template supports it.
//
// Core query_report.js prints the generic table whenever columns are picked,
// dropping the report's template (General Ledger's "Statement of Accounts").
// A template that carries the marker "isoft:pick-columns" (served by
// overrides/report_print_format.py) is used anyway: the picked fieldnames go to
// it as report.__isoft_picked and as `columns`, and it lays them out in its own
// design. Reports without the marker keep core's behaviour.
(function () {
	const QR = frappe.views && frappe.views.QueryReport && frappe.views.QueryReport.prototype;
	if (!QR || QR.__isoft_pick_columns) return;
	QR.__isoft_pick_columns = true;
	const MARK = "isoft:pick-columns";

	["print_report", "pdf_report"].forEach((method) => {
		const core = QR[method];
		QR[method] = function (print_settings) {
			const format = this.report_settings && this.report_settings.html_format;
			const picked = print_settings && print_settings.columns;
			if (!picked || !picked.length || !format || format.indexOf(MARK) === -1) {
				return core.apply(this, arguments);
			}
			const settings = Object.assign({}, print_settings);
			delete settings.columns; // so core renders the report template, not the generic table
			this.__isoft_picked = picked;
			try {
				return core.call(this, settings);
			} finally {
				this.__isoft_picked = null;
			}
		};
	});

	const core_columns = QR.get_columns_for_print;
	QR.get_columns_for_print = function () {
		const picked = this.__isoft_picked;
		if (picked) {
			return this.get_visible_columns().filter((column) => picked.includes(column.fieldname));
		}
		return core_columns.apply(this, arguments);
	};
})();
