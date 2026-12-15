// Saving right after typing in a Code or Text Editor field stored the old text.
//
// Frappe v13 copies an editor's content into the form 300 ms after the last
// keystroke (a debounce in controls/code.js and controls/text_editor.js). A
// Save click or Ctrl+S inside that window saved the document without the last
// edit; the editor kept showing it and the form stayed "Not Saved", so it looked
// saved until the print or a reload showed the old version (print formats,
// client/server scripts, report queries, email templates...).
//
// Fix: each editor marks itself pending when the user changes it, and the
// form's save first copies every pending editor into the document. Nothing
// changes when no edit is pending.
(function () {
	const form = frappe.ui.form;
	if (!form || !form.ControlCode || !form.Form || form.ControlCode.prototype.__isoft_save_flush) return;
	const Code = form.ControlCode.prototype;
	Code.__isoft_save_flush = true;

	// Code (Ace): any edit marks the field pending.
	const make_ace_editor = Code.make_ace_editor;
	Code.make_ace_editor = function () {
		const fresh = !this.editor;
		const out = make_ace_editor.apply(this, arguments);
		if (fresh && this.editor) {
			this.editor.session.on("change", () => { this.__isoft_pending = true; });
		}
		return out;
	};

	// Text Editor (Quill): only user edits, as core's own handler does.
	const TextEditor = form.ControlTextEditor && form.ControlTextEditor.prototype;
	if (TextEditor && TextEditor.bind_events) {
		const bind_events = TextEditor.bind_events;
		TextEditor.bind_events = function () {
			const out = bind_events.apply(this, arguments);
			this.quill && this.quill.on("text-change", (delta, old, source) => {
				if (source !== "api") this.__isoft_pending = true;
			});
			return out;
		};
	}

	// Core's debounced handler lands here too: once the value is in the model,
	// nothing is pending any more.
	const set_in_model = Code.parse_validate_and_set_in_model;
	Code.parse_validate_and_set_in_model = function () {
		this.__isoft_pending = false;
		return set_in_model.apply(this, arguments);
	};

	const save = form.Form.prototype.save;
	form.Form.prototype.save = function () {
		const args = arguments;
		const pending = (this.fields || []).filter((f) => f && f.__isoft_pending && f.get_input_value);
		if (!pending.length) return save.apply(this, args);
		return Promise.all(pending.map((f) => f.parse_validate_and_set_in_model(f.get_input_value())))
			.then(() => save.apply(this, args));
	};
})();
