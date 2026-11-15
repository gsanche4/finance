// On the mass-change page: typing in a field ticks its "Change ..." box.
(function () {
  "use strict";
  var form = document.getElementById("bulk-edit-form");
  if (!form) return;
  function tick(event) {
    var field = event.target.closest(".bulk-field");
    if (!field || event.target.type === "checkbox") return;
    field.querySelector("input[type=checkbox]").checked = true;
  }
  form.addEventListener("input", tick);
  form.addEventListener("change", tick);
})();
