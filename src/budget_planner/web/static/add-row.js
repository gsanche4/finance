// "+ Add" on a list page: opens the draft row at the top of the table. Typing a
// name and pressing Enter (or leaving the row) saves it; leaving it blank, or
// pressing Escape, cancels. The server checks the name and answers with the page.
(function () {
  "use strict";

  var button = document.querySelector("[data-add-row]");
  var row = button && document.getElementById(button.dataset.addRow);
  if (!row) return;
  var input = row.querySelector("input");
  var empty = document.querySelector("#add-row-root .empty");
  var sent = false;

  function open() {
    row.hidden = false;
    if (empty) empty.hidden = true;
    input.focus();
  }

  function cancel() {
    row.hidden = true;
    input.value = "";
    input.classList.remove("invalid");
    var problem = row.querySelector(".cell-error");
    if (problem) problem.remove();
    var rows = document.querySelectorAll("#add-row-root tbody tr");
    if (empty && rows.length === 1) empty.hidden = false;
  }

  // A name: save. Blank: cancel.
  function settle() {
    if (sent) return;
    if (input.value.trim() === "") { cancel(); return; }
    sent = true;
    input.form.requestSubmit();
  }

  button.addEventListener("click", open);
  row.addEventListener("keydown", function (event) {
    if (event.key === "Enter") { event.preventDefault(); settle(); }
    else if (event.key === "Escape") { event.preventDefault(); cancel(); button.focus(); }
  });
  row.addEventListener("focusout", function (event) {
    if (row.hidden || (event.relatedTarget && row.contains(event.relatedTarget))) return;
    setTimeout(function () {
      if (!row.contains(document.activeElement)) settle();
    }, 0);
  });

  if (!row.hidden) input.focus();     // the server sent it back open, with a problem
})();
