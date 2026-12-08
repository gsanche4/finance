// Click-to-edit cells and row selection for the Expenses table.
// The page works without this file: every merchant still links to the full
// edit form. Everything is saved by the server, which checks it with the same
// rules as the form; this file only asks and shows the answer.
(function () {
  "use strict";

  var root = document.getElementById("expenses-root");
  if (!root) return;
  var csrf = root.dataset.csrf;
  var back = root.dataset.next;
  var group = root.dataset.group;

  // ---- editing one cell ----------------------------------------------------

  function makeInput(td) {
    var kind = td.dataset.kind;
    var input;
    if (kind === "card" || kind === "frequency") {
      input = document.createElement("select");
      var source = document.getElementById("options-" + kind);
      Array.prototype.forEach.call(source.options, function (option) {
        input.appendChild(option.cloneNode(true));
      });
    } else {
      input = document.createElement("input");
      input.type = kind === "date" ? "date" : "text";
      if (kind === "money") input.inputMode = "decimal";
      if (kind === "category") input.setAttribute("list", "category-options");
      if (kind === "merchant") input.setAttribute("list", "merchant-options");
      input.autocomplete = "off";
    }
    input.value = td.dataset.value;
    input.className = "cell-input";
    input.setAttribute("aria-label", td.dataset.label);
    return input;
  }

  function startEdit(td) {
    if (td.classList.contains("editing") || td.classList.contains("saving")) return;
    var holder = td.querySelector(".cell-text") || td;
    var original = td.dataset.value;
    var shown = Array.prototype.slice.call(holder.childNodes);
    var input = makeInput(td);
    var done = false;
    var message = document.createElement("span");
    message.className = "cell-error";
    message.setAttribute("role", "alert");

    td.classList.add("editing");
    holder.replaceChildren(input);
    input.focus();
    if (input.select && input.type === "text") input.select();

    function restore() {
      done = true;
      td.classList.remove("editing");
      holder.replaceChildren.apply(holder, shown);
    }

    function fail(text) {
      done = false;
      td.classList.remove("saving");
      input.disabled = false;
      input.classList.add("invalid");
      message.textContent = text;
      if (!message.parentNode) holder.appendChild(message);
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
      var body = new URLSearchParams({
        csrf_token: csrf, next: back, group: group,
        field: td.dataset.field, value: input.value,
        section: td.closest("table").dataset.section || "",
      });
      fetch(td.dataset.url, { method: "POST", body: body, credentials: "same-origin" })
        .then(function (response) {
          return response.text().then(function (text) { return [response.ok, text]; });
        })
        .then(function (result) {
          if (!result[0]) { fail(result[1]); return; }
          var holderTemplate = document.createElement("template");
          holderTemplate.innerHTML = result[1].trim();
          var fresh = holderTemplate.content.firstElementChild;
          fresh.querySelector("input[name=ids]").checked = wasChecked;
          row.replaceWith(fresh);
          var cell = fresh.querySelector('td[data-field="' + td.dataset.field + '"]');
          if (cell) cell.classList.add("cell-saved");
          updateCount();
        })
        .catch(function () { fail("Could not save. Is the app still running?"); });
    }

    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); commit(); }
      else if (event.key === "Escape") { event.preventDefault(); restore(); td.focus(); }
    });
    if (input.tagName === "SELECT") input.addEventListener("change", commit);
    input.addEventListener("blur", function () { setTimeout(commit, 0); });
  }

  root.addEventListener("click", function (event) {
    if (event.target.closest("a, button, input, select")) return;
    var td = event.target.closest("td.cell");
    if (td) startEdit(td);
  });

  root.addEventListener("keydown", function (event) {
    if (event.target.matches("td.cell, .cell-text") && (event.key === "Enter" || event.key === "F2")) {
      event.preventDefault();
      startEdit(event.target.closest("td.cell"));
    }
  });

  // ---- choosing rows for a mass change ----------------------------------------

  var bulkButton = document.getElementById("bulk-button");
  var deleteButton = document.getElementById("delete-button");
  var bulkCount = document.getElementById("bulk-count");

  function updateCount() {
    var n = root.querySelectorAll("input[name=ids]:checked").length;
    if (bulkCount) bulkCount.textContent = n ? "(" + n + ")" : "";
    if (bulkButton) bulkButton.disabled = n === 0;
    if (deleteButton) deleteButton.disabled = n === 0;
  }

  root.addEventListener("change", function (event) {
    var box = event.target;
    if (box.matches(".select-all")) {
      var table = box.closest("table");
      Array.prototype.forEach.call(table.querySelectorAll("input[name=ids]"), function (each) {
        each.checked = box.checked;
      });
    }
    if (box.matches(".select-all, input[name=ids]")) updateCount();
  });

  updateCount();
})();
