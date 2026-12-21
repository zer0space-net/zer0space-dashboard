/* Applies the stored look before first paint.

   Loaded as a plain blocking script in <head>, ahead of everything else. It is
   tiny and touches nothing but <html>; with `defer` the browser is free to paint
   the server default first and then snap to the user's choice, and between two
   looks this different that is a visible flash.

   Two independent settings live here:

   - the STYLE (`zs-style`): "serious" is the default, a flat grey-black UI with
     white as its only accent. "color" is the original look: starfield, accent
     colour, May. Stored per browser, like the language, because the landing and
     login pages need it before anybody is signed in.
   - the ACCENT (`zs-theme`), which only shows in the color style. It is stored
     per browser AND per account (users.theme). localStorage wins here because it
     is available synchronously; app.js reconciles it once /api/me answers.

   Music and Crimson are served from the same origin and read the same two keys,
   so a switch here carries over to them. If the names or values change, change
   them there too. */
(function () {
  'use strict';

  var root = document.documentElement;

  /* --- Accent ------------------------------------------------------------ */

  var PRESETS = ['aurora', 'cyan', 'violet', 'ember', 'mint', 'rose'];

  function apply(value) {
    if (!value) return;
    if (PRESETS.indexOf(value) !== -1) {
      root.setAttribute('data-theme', value);
      root.style.removeProperty('--accent');
    } else if (/^#[0-9a-f]{6}$/i.test(value)) {
      // A custom hex has no preset to select, so the variable is set directly
      // and data-theme is parked on a name that defines nothing else.
      root.setAttribute('data-theme', 'custom');
      root.style.setProperty('--accent', value);
    }
  }

  try {
    apply(localStorage.getItem('zs-theme'));
  } catch (e) { /* storage blocked — the default accent is a fine outcome */ }

  window.ZS_THEME = {
    presets: PRESETS,
    apply: apply,
    save: function (value) {
      apply(value);
      try { localStorage.setItem('zs-theme', value); } catch (e) { /* ignore */ }
    },
    current: function () {
      try { return localStorage.getItem('zs-theme') || 'aurora'; } catch (e) { return 'aurora'; }
    }
  };

  /* --- Style ------------------------------------------------------------- */

  var STYLE_KEY = 'zs-style';

  function currentStyle() {
    return root.getAttribute('data-style') === 'color' ? 'color' : 'serious';
  }

  function syncControls() {
    var style = currentStyle();
    document.querySelectorAll('[data-style-toggle]').forEach(function (node) {
      node.setAttribute('aria-checked', String(style === 'serious'));
    });
    document.querySelectorAll('[data-style-set]').forEach(function (node) {
      node.setAttribute('aria-pressed', String(node.getAttribute('data-style-set') === style));
    });
  }

  function applyStyle(value) {
    // Anything but an explicit "color" is the default, including a missing or
    // mangled value.
    var next = value === 'color' ? 'color' : 'serious';
    var changed = next !== currentStyle();
    root.setAttribute('data-style', next);
    var icon = document.querySelector('link[rel="icon"]');
    if (icon) icon.setAttribute('href', '/static/img/' + (next === 'color' ? 'favicon.svg' : 'favicon-serious.svg'));
    syncControls();
    // The starfield starts and stops on this, and a few strings differ between
    // the looks (the '@serious' keys in i18n.js).
    if (changed) window.dispatchEvent(new CustomEvent('stylechange:zs', { detail: { style: next } }));
  }

  function saveStyle(value) {
    try { localStorage.setItem(STYLE_KEY, value); } catch (e) { /* ignore */ }
    applyStyle(value);
  }

  try {
    applyStyle(localStorage.getItem(STYLE_KEY));
  } catch (e) { applyStyle('serious'); }

  document.addEventListener('DOMContentLoaded', syncControls);

  document.addEventListener('click', function (event) {
    var choice = event.target.closest('[data-style-set]');
    if (choice) { saveStyle(choice.getAttribute('data-style-set')); return; }
    if (event.target.closest('[data-style-toggle]')) {
      saveStyle(currentStyle() === 'serious' ? 'color' : 'serious');
    }
  });

  /* Another tab, or Music/Crimson, changed it. `storage` never fires in the tab
     that wrote the value. */
  window.addEventListener('storage', function (event) {
    if (event.key === STYLE_KEY) applyStyle(event.newValue);
  });

  window.ZS_STYLE = { current: currentStyle, save: saveStyle };
})();
