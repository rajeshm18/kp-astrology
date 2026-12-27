// Runs before first paint (classic script) so a saved theme / Classic dark mode does not flash.
// "kp.uiTheme" mirrors the "theme" key of data/settings.json (js/theme.js keeps them in step).
try {
  var t = localStorage.getItem("kp.uiTheme");
  if (t && t !== "classic" && /^(temple|cosmic|royal|rose|stars|sandal)$/.test(t)) document.documentElement.dataset.theme = t;
  else if (localStorage.getItem("kp.theme") === "dark") document.documentElement.dataset.theme = "dark";
} catch (e) { /* storage unavailable */ }
