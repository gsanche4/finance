// Rename in the table: click a name, type, press Enter (or click away) to save;
// Escape cancels. The server checks the name and answers; this file only asks
// and shows the answer.
(function () {
  "use strict";

  var root = document.querySelector("[data-csrf]");
  if (!root) return;
  var csrf = root.dataset.csrf;

  function startEdit(td) {
    if (td.classList.contains("editing")) return;
    var original = td.dataset.value;
    var shown = Array.prototype.slice.call(td.childNodes);
    var input = document.createElement("input");
    input.type = "text";
    input.autocomplete = "off";
    input.value = original;
    input.className = "cell-input";
    input.setAttribute("aria-label", td.dataset.label);
    var message = document.createElement("span");
    message.className = "cell-error";
    message.setAttribute("role", "alert");
    var done = false;

    td.classList.add("editing");
    td.replaceChildren(input);
    input.focus();
    input.select();

    function restore() {
      done = true;
      td.classList.remove("editing");
      td.replaceChildren.apply(td, shown);
    }

    function fail(text) {
      done = false;
      input.disabled = false;
      input.classList.add("invalid");
      message.textContent = text;
      if (!message.parentNode) td.appendChild(message);
      input.focus();
    }

    function commit() {
      if (done) return;
      if (input.value.trim() === original) { restore(); return; }
      done = true;
      input.disabled = true;
      var data = new URLSearchParams({ csrf_token: csrf, value: input.value });
      fetch(td.dataset.url, { method: "POST", body: data, credentials: "same-origin" })
        .then(function (response) {
          return response.text().then(function (text) { return [response.ok, text]; });
        })
        .then(function (result) {
          if (result[0]) { window.location.reload(); return; }   // the list is sorted by name
          fail(result[1]);
        })
        .catch(function () { fail("Could not save. Is the app still running?"); });
    }

    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); commit(); }
      else if (event.key === "Escape") { event.preventDefault(); restore(); td.focus(); }
    });
    input.addEventListener("blur", function () { setTimeout(commit, 0); });
  }

  document.addEventListener("click", function (event) {
    if (event.target.closest("a, button, input, select")) return;
    var td = event.target.closest("td.name-cell");
    if (td) startEdit(td);
  });
  document.addEventListener("keydown", function (event) {
    if (event.target.matches("td.name-cell") && (event.key === "Enter" || event.key === "F2")) {
      event.preventDefault();
      startEdit(event.target);
    }
  });
})();
