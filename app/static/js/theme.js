// Loaded in <head> before the page paints, so a saved theme never flashes.
(function () {
  var saved = null;
  try {
    saved = localStorage.getItem("elix_theme");
  } catch (e) {
    /* storage can be blocked; the system setting is used then */
  }
  if (saved === "light" || saved === "dark") {
    document.documentElement.setAttribute("data-theme", saved);
  }
})();
