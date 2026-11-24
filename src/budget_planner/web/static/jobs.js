// The Jobs table: click a cell to edit it, add a row by filling it in. The
// server checks everything; this file only asks and shows the answer.
(function () {
  "use strict";

  var root = document.getElementById("jobs-root");
  if (!root) return;
  var csrf = root.dataset.csrf;
  var body = document.getElementById("jobs-body");
  var empty = document.getElementById("jobs-empty");

  var FREQUENCIES = [["biweekly", "Every 2 weeks"], ["weekly", "Every week"]];

  function makeSelect(value) {
    var select = document.createElement("select");
    FREQUENCIES.forEach(function (pair) {
      var option = document.createElement("option");
      option.value = pair[0];
      option.textContent = pair[1];
      select.appendChild(option);
    });
    select.value = value;
    return select;
  }

  function makeInput(kind, value, label) {
    var input;
    if (kind === "select") {
      input = makeSelect(value);
    } else {
      input = document.createElement("input");
      input.type = kind === "date" ? "date" : "text";
      if (kind !== "text" && kind !== "date") input.inputMode = "decimal";
      input.autocomplete = "off";
      input.value = value;
    }
    input.className = "cell-input";
    input.setAttribute("aria-label", label);
    return input;
  }

  // ---- editing one cell ----------------------------------------------------

  function startEdit(td) {
    if (td.classList.contains("editing") || td.classList.contains("saving")) return;
    var original = td.dataset.value;
    var shown = Array.prototype.slice.call(td.childNodes);
    var input = makeInput(td.dataset.kind, original, td.dataset.label);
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
          row.replaceWith(fresh);
          var cell = fresh.querySelector('td[data-field="' + td.dataset.field + '"]');
          if (cell) cell.classList.add("cell-saved");
        })
        .catch(function () { fail("Could not save. Is the app still running?"); });
    }

    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); commit(); }
      else if (event.key === "Escape") { event.preventDefault(); restore(); td.focus(); }
    });
    input.addEventListener("blur", function () { setTimeout(commit, 0); });
    if (input.tagName === "SELECT") input.addEventListener("change", commit);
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

  var addButton = document.getElementById("add-job");
  var draft = null;

  // [field, label, kind, start value, cell class, needed to save]
  var COLUMNS = [
    ["name", "Job", "text", "", "", true],
    ["hourly_rate", "Hourly rate", "money", "", "num", true],
    ["frequency", "Pays", "select", "biweekly", "", false],
    ["first_check_date", "First check", "date", "", "hide-narrow", true],
    ["days_from_period_end_to_check", "Days from the last day of the pay period to the check", "number", "6", "hide-medium", false],
    ["unpaid_meal_minutes", "Unpaid meal minutes", "number", "0", "num hide-medium", false],
    ["tax_percent", "Tax percent (leave blank for none)", "percent", "", "num hide-narrow", false],
    ["take_home_percent", "Take-home percent (instead of tax)", "percent", "", "num hide-narrow", false],
    ["estimated_hours", "Estimated hours per pay period (leave blank to use your average)", "number", "", "num hide-narrow", false],
  ];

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
    COLUMNS.forEach(function (column) {
      var td = document.createElement("td");
      if (column[4]) td.className = column[4];
      var input = makeInput(column[2], column[3], column[1]);
      input.name = column[0];
      td.appendChild(input);
      draft.appendChild(td);
    });
    var last = document.createElement("td");
    var message = document.createElement("span");
    message.className = "cell-error";
    message.setAttribute("role", "alert");
    message.hidden = true;
    last.appendChild(message);
    draft.appendChild(last);
    body.insertBefore(draft, body.firstChild);
    draft.querySelector("input").focus();

    var saving = false;

    function values() {
      var found = {};
      Array.prototype.forEach.call(draft.querySelectorAll("input, select"), function (input) {
        found[input.name] = input.value.trim();
      });
      return found;
    }

    function complain(text) {
      message.textContent = text;
      message.hidden = false;
    }

    // Complete: save. Only the starting values: cancel. In between: say what is missing.
    function settle() {
      if (saving || !draft) return;
      var found = values();
      var touched = COLUMNS.some(function (column) { return found[column[0]] !== column[3]; });
      if (!touched) { cancelDraft(); return; }
      var missing = COLUMNS.filter(function (column) { return column[5] && found[column[0]] === ""; });
      if (missing.length) {
        complain("Fill in the job, hourly rate and first check date, or clear the row to cancel.");
        return;
      }
      saving = true;
      var data = new URLSearchParams(found);
      data.set("csrf_token", csrf);
      fetch(root.dataset.addUrl, { method: "POST", body: data, credentials: "same-origin" })
        .then(function (response) {
          return response.text().then(function (text) { return [response.ok, text]; });
        })
        .then(function (result) {
          saving = false;
          if (!result[0]) { complain(result[1]); return; }
          window.location.reload();      // the list is sorted by name, so let the server place it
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
})();
