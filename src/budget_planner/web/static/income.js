// The Income table: click a cell to edit it, add a row by filling it in, and
// pick rows to delete. The server checks everything; this file only asks and
// shows the answer.
(function () {
  "use strict";

  var root = document.getElementById("income-root");
  if (!root) return;
  var csrf = root.dataset.csrf;
  var body = document.getElementById("income-body");
  var empty = document.getElementById("income-empty");

  // ---- keeping the summary and the source suggestions current ------------------

  function refreshSummary() {
    fetch(window.location.href, { credentials: "same-origin" })
      .then(function (response) { return response.text(); })
      .then(function (text) {
        var page = new DOMParser().parseFromString(text, "text/html");
        ["income-summary", "source-list"].forEach(function (id) {
          var fresh = page.getElementById(id);
          var current = document.getElementById(id);
          if (fresh && current) current.replaceWith(fresh);
        });
      })
      .catch(function () { /* the numbers update on the next reload */ });
  }

  // ---- editing one cell ----------------------------------------------------

  function makeInput(td) {
    var input = document.createElement("input");
    input.type = td.dataset.kind === "date" ? "date" : "text";
    if (td.dataset.kind === "money") input.inputMode = "decimal";
    input.autocomplete = "off";
    input.value = td.dataset.value;
    input.className = "cell-input";
    input.setAttribute("aria-label", td.dataset.label);
    if (td.dataset.field === "source") input.setAttribute("list", "source-list");
    return input;
  }

  function startEdit(td) {
    if (td.classList.contains("editing") || td.classList.contains("saving")) return;
    var original = td.dataset.value;
    var shown = Array.prototype.slice.call(td.childNodes);
    var input = makeInput(td);
    var done = false;
    var message = document.createElement("span");
    message.className = "cell-error";
    message.setAttribute("role", "alert");

    td.classList.add("editing");
    td.replaceChildren(input);
    input.focus();
    if (input.type === "text") input.select();

    function restore() {
      done = true;
      td.classList.remove("editing");
      td.replaceChildren.apply(td, shown);
    }

    function fail(text) {
      done = false;
      td.classList.remove("saving");
      input.disabled = false;
      input.classList.add("invalid");
      message.textContent = text;
      if (!message.parentNode) td.appendChild(message);
      input.focus();
    }

    function commit() {
      if (done) return;
      if (input.value === original) { restore(); return; }
      done = true;
      input.disabled = true;
      td.classList.add("saving");
      var row = td.closest("tr");
      var wasChecked = row.querySelector("input[name=ids]").checked;
      var data = new URLSearchParams({
        csrf_token: csrf, field: td.dataset.field, value: input.value,
      });
      fetch(td.dataset.url, { method: "POST", body: data, credentials: "same-origin" })
        .then(function (response) {
          return response.text().then(function (text) { return [response.ok, text]; });
        })
        .then(function (result) {
          if (!result[0]) { fail(result[1]); return; }
          var holder = document.createElement("template");
          holder.innerHTML = result[1].trim();
          var fresh = holder.content.firstElementChild;
          fresh.querySelector("input[name=ids]").checked = wasChecked;
          row.replaceWith(fresh);
          var cell = fresh.querySelector('td[data-field="' + td.dataset.field + '"]');
          if (cell) cell.classList.add("cell-saved");
          updateCount();
          refreshSummary();
        })
        .catch(function () { fail("Could not save. Is the app still running?"); });
    }

    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); commit(); }
      else if (event.key === "Escape") { event.preventDefault(); restore(); td.focus(); }
    });
    input.addEventListener("blur", function () { setTimeout(commit, 0); });
  }

  body.addEventListener("click", function (event) {
    if (event.target.closest("a, button, input, select")) return;
    var td = event.target.closest("td.cell");
    if (td) startEdit(td);
  });

  body.addEventListener("keydown", function (event) {
    if (event.target.matches("td.cell") && (event.key === "Enter" || event.key === "F2")) {
      event.preventDefault();
      startEdit(event.target);
    }
  });

  // ---- adding a row ---------------------------------------------------------

  var addButton = document.getElementById("add-paycheck");
  var draft = null;

  function field(name, label, type) {
    var td = document.createElement("td");
    var input = document.createElement("input");
    input.type = type;
    input.name = name;
    input.className = "cell-input";
    input.autocomplete = "off";
    if (name !== "source" && name !== "check_date") input.inputMode = "decimal";
    input.setAttribute("aria-label", label);
    if (name === "source") input.setAttribute("list", "source-list");
    td.appendChild(input);
    if (name !== "source" && name !== "check_date") td.className = "num";
    return td;
  }

  function cancelDraft() {
    if (draft) draft.remove();
    draft = null;
    if (empty && !body.querySelector("tr")) empty.hidden = false;
  }

  function startDraft() {
    if (draft) { draft.querySelector("input").focus(); return; }
    if (empty) empty.hidden = true;
    draft = document.createElement("tr");
    draft.className = "draft-row";
    draft.appendChild(document.createElement("td"));
    draft.appendChild(field("check_date", "Check date", "date"));
    draft.appendChild(field("source", "Source", "text"));
    draft.appendChild(field("gross", "Gross (optional)", "text"));
    draft.appendChild(field("federal_tax", "Federal tax (optional)", "text"));
    draft.appendChild(field("state_tax", "State tax (optional)", "text"));
    draft.appendChild(document.createElement("td"));      // Other: worked out, not typed
    draft.appendChild(field("amount", "Take home", "text"));
    var message = document.createElement("span");
    message.className = "cell-error";
    message.setAttribute("role", "alert");
    message.hidden = true;
    draft.querySelector("input[name=amount]").parentNode.appendChild(message);
    body.insertBefore(draft, body.firstChild);
    draft.querySelector("input").focus();

    var saving = false;

    function values() {
      var found = {};
      Array.prototype.forEach.call(draft.querySelectorAll("input"), function (input) {
        found[input.name] = input.value.trim();
      });
      return found;
    }

    function complain(text) {
      message.textContent = text;
      message.hidden = false;
    }

    // Complete: save. Entirely blank: cancel. Anything between: say what is missing.
    function settle() {
      if (saving || !draft) return;
      var found = values();
      // The taxes are optional: only the first three decide save, cancel or "missing".
      var required = ["check_date", "source", "amount"];
      var filled = required.filter(function (name) { return found[name] !== ""; });
      var anyTax = found.gross !== "" || found.federal_tax !== "" || found.state_tax !== "";
      if (filled.length === 0 && !anyTax) { cancelDraft(); return; }
      if (filled.length < 3) {
        complain("Fill in the check date, source and take home, or clear the row to cancel.");
        return;
      }
      saving = true;
      var data = new URLSearchParams({
        csrf_token: csrf, check_date: found.check_date,
        source: found.source, amount: found.amount,
        federal_tax: found.federal_tax, state_tax: found.state_tax, gross: found.gross,
      });
      fetch(root.dataset.addUrl, { method: "POST", body: data, credentials: "same-origin" })
        .then(function (response) {
          return response.text().then(function (text) { return [response.ok, text]; });
        })
        .then(function (result) {
          saving = false;
          if (!result[0]) { complain(result[1]); return; }
          window.location.reload();      // the list shows newest first, so let the server place it
        })
        .catch(function () { saving = false; complain("Could not save. Is the app still running?"); });
    }

    draft.addEventListener("focusout", function (event) {
      var next = event.relatedTarget;
      if (next && draft && draft.contains(next)) return;
      setTimeout(function () {
        if (draft && !draft.contains(document.activeElement)) settle();
      }, 0);
    });
    draft.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); settle(); }
      else if (event.key === "Escape") { event.preventDefault(); cancelDraft(); addButton.focus(); }
    });
  }

  addButton.addEventListener("click", startDraft);

  // ---- choosing rows to delete ------------------------------------------------

  var deleteButton = document.getElementById("delete-button");
  var count = document.getElementById("bulk-count");

  function updateCount() {
    var n = root.querySelectorAll("input[name=ids]:checked").length;
    if (count) count.textContent = n ? "(" + n + ")" : "";
    if (deleteButton) deleteButton.disabled = n === 0;
  }

  root.addEventListener("change", function (event) {
    var box = event.target;
    if (box.matches(".select-all")) {
      Array.prototype.forEach.call(root.querySelectorAll("input[name=ids]"), function (each) {
        each.checked = box.checked;
      });
    }
    if (box.matches(".select-all, input[name=ids]")) updateCount();
  });

  updateCount();
})();
