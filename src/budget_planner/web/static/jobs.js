// The Jobs table: click a cell to edit it. The server checks everything; this
// file only asks and shows the answer.
(function () {
  "use strict";

  var root = document.getElementById("jobs-root");
  if (!root) return;
  var csrf = root.dataset.csrf;
  var body = document.getElementById("jobs-body");
  if (!body) return;

  function makeInput(kind, value, label) {
    var input = document.createElement("input");
    input.type = kind === "date" ? "date" : "text";
    if (kind !== "text" && kind !== "date") input.inputMode = "decimal";
    input.autocomplete = "off";
    input.value = value;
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
})();
