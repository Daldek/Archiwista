"""Build-free browser interface served at ``/`` and ``/static/`` (A-ADR-028).

``index.html`` loads ``src/boot.js``, which loads ``src/main.js`` and loads the
page once more when a module could not be fetched (ES modules: Preact and htm,
no build step and no CDN); ``vendor/`` holds the pinned third-party files listed with
their licenses in ``vendor/vendor.json``; ``nogat/`` holds the components taken
from Nogat's former GUI kit, Archiwista's own code (A-ADR-069: the menu
„Aplikacje”, the hand-off, the strip of the data providers' lines
``<nogat-sources>``, the base maps, the map legend, the charts, the reports),
and beside them the copies of Nogat's tokens, marks and social image;
``styles.css`` is the shared stylesheet.
"""
