// Before the first paint (Nogat design/README.md, Theme; A-ADR-068): the theme chosen with
// „Motyw” in the top bar, kept in this browser under the kit's key "nogat-theme"; "auto" or
// nothing follows the system (tokens.css). A file of its own, first in <head> of the page and
// of the guide, since the CSP allows no inline script; src/theme.js switches it later.
(function () {
  try {
    var theme = localStorage.getItem("nogat-theme");
    if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
  } catch (error) {
    // Storage blocked: the system's theme.
  }
})();
