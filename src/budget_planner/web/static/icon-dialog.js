// Merchants page: the picture dialog. Hover a picture and click it to open the
// dialog for that merchant. The server checks the file; this only opens and closes.
(function () {
  "use strict";

  var dialog = document.getElementById("icon-dialog");
  if (!dialog || typeof dialog.showModal !== "function") return;
  var form = document.getElementById("icon-form");
  var file = document.getElementById("icon-file");
  var save = document.getElementById("icon-save");
  var remove = document.getElementById("icon-remove");

  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-icon-edit]");
    if (!button) return;
    form.reset();
    form.action = button.dataset.action;
    document.getElementById("icon-dialog-name").textContent = button.dataset.name;
    remove.hidden = !button.dataset.hasIcon;
    save.disabled = true;
    dialog.showModal();
  });

  file.addEventListener("change", function () { save.disabled = !file.files.length; });
  document.getElementById("icon-cancel").addEventListener("click", function () { dialog.close(); });
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) dialog.close();       // a click on the dimmed background
  });
})();
