// Click (or press Enter/Space on) a forecast row to show or hide what it is made of.
(function () {
  "use strict";
  function toggle(row) {
    var lines = document.querySelectorAll('.detail-line[data-group="' + row.getAttribute("data-detail") + '"]');
    var open = row.getAttribute("aria-expanded") !== "true";
    Array.prototype.forEach.call(lines, function (line) { line.hidden = !open; });
    row.setAttribute("aria-expanded", open ? "true" : "false");
    var chev = row.querySelector(".chev");
    if (chev) { chev.textContent = open ? "▾" : "▸"; }
  }
  document.addEventListener("click", function (event) {
    var row = event.target.closest(".pivot-row");
    if (row) { toggle(row); }
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" && event.key !== " ") { return; }
    var row = event.target.closest && event.target.closest(".pivot-row");
    if (row) { event.preventDefault(); toggle(row); }
  });
})();
