// Tooltips for the charts: hover or focus a column or ring part and its numbers appear.
// The first "|" part of data-tip is the heading, the rest are lines. Drawing is done
// by the server; this file only shows and hides the tip.
(function () {
  "use strict";
  var tip = null;

  function show(target, x, y) {
    var parts = (target.getAttribute("data-tip") || "").split("|");
    if (!parts[0]) return;
    if (!tip) {
      tip = document.createElement("div");
      tip.className = "chart-tip";
      tip.setAttribute("role", "tooltip");
      document.body.appendChild(tip);
    }
    tip.replaceChildren();
    parts.forEach(function (text, i) {
      var line = document.createElement(i === 0 ? "strong" : "span");
      line.textContent = text;
      tip.appendChild(line);
      if (i > 0 && i < parts.length - 1) tip.appendChild(document.createElement("br"));
    });
    tip.hidden = false;
    var box = tip.getBoundingClientRect();
    var left = Math.min(x + 14, window.innerWidth - box.width - 8);
    var top = y - box.height - 12;
    if (top < 8) top = y + 18;
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = top + "px";
  }

  function hide() { if (tip) tip.hidden = true; }

  document.addEventListener("mousemove", function (event) {
    var target = event.target.closest && event.target.closest("[data-tip]");
    if (target) show(target, event.clientX, event.clientY); else hide();
  });
  document.addEventListener("focusin", function (event) {
    var target = event.target.closest && event.target.closest("[data-tip]");
    if (!target) return;
    var box = target.getBoundingClientRect();
    show(target, box.left + box.width / 2, box.top);
  });
  document.addEventListener("focusout", hide);
  document.addEventListener("scroll", hide, true);
})();
