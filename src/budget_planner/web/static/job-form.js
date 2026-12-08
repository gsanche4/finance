// The job form: show only the boxes that apply to the chosen kind of pay and
// pay calendar. Without this script every box shows, and the server ignores
// the ones that do not apply.
(function () {
  "use strict";

  var form = document.getElementById("job-form");
  if (!form) return;

  function update() {
    Array.prototype.forEach.call(form.querySelectorAll("[data-when]"), function (block) {
      var chosen = form.elements[block.dataset.when].value;
      block.hidden = block.dataset.is.split(" ").indexOf(chosen) === -1;
    });
  }

  form.addEventListener("change", update);
  update();
})();
