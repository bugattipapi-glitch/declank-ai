// Customer library: unlocks the encrypted files with the customer password, in the browser.
// The files are built by site-src/library.py. The password is never stored on the site:
// it makes the decryption key, and only that key is remembered on this device.
(function () {
  'use strict';
  var manifestEl = document.getElementById('library-manifest');
  if (!manifestEl || !window.crypto || !crypto.subtle) return;
  var M = JSON.parse(manifestEl.textContent);
  var STORE = 'declank-library-key';
  var key = null;
  var pendingId = null;
  var current = null;

  var $ = function (id) { return document.getElementById(id); };
  var gate = $('lib-gate'), open = $('lib-open'), form = $('lib-unlock'), pass = $('lib-pass'), msg = $('lib-msg');
  var intro = $('lib-intro'), reader = $('lib-reader'), doc = $('lib-doc'), meta = $('lib-reader-meta');
  var pager = $('lib-pager'), dl = $('lib-dl'), crumbDoc = $('lib-crumb-doc');

  function fromB64(s) {
    var bin = atob(s), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function toB64(bytes) {
    var bin = '';
    bytes = new Uint8Array(bytes);
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin);
  }
  function store(get, value) {
    try {
      if (get) return localStorage.getItem(STORE);
      if (value === null) localStorage.removeItem(STORE); else localStorage.setItem(STORE, value);
    } catch (e) { return null; }
  }

  function deriveKey(password) {
    var bytes = new TextEncoder().encode(password.trim().toLowerCase());
    return crypto.subtle.importKey('raw', bytes, 'PBKDF2', false, ['deriveKey']).then(function (base) {
      return crypto.subtle.deriveKey(
        { name: 'PBKDF2', salt: fromB64(M.kdf.salt), iterations: M.kdf.iterations, hash: 'SHA-256' },
        base, { name: 'AES-GCM', length: 256 }, true, ['decrypt']);
    });
  }
  function decrypt(k, box) {
    return crypto.subtle.decrypt({ name: 'AES-GCM', iv: fromB64(box.iv) }, k, fromB64(box.ct))
      .then(function (buf) { return new Uint8Array(buf); });
  }
  function works(k) {
    return decrypt(k, M.check).then(function () { return true; }, function () { return false; });
  }
  function fetchBox(url) {
    return fetch(url, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error('fetch');
      return r.json();
    });
  }

  function save(name, bytes, type) {
    var url = URL.createObjectURL(new Blob([bytes], { type: type }));
    var a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }

  // The site scrolls smoothly; opening a file should land at its top straight away.
  function jumpToTop() {
    var root = document.documentElement, was = root.style.scrollBehavior;
    root.style.scrollBehavior = 'auto';
    void getComputedStyle(root).scrollBehavior; // apply the style before scrolling
    try { window.scrollTo({ top: 0, left: 0, behavior: 'instant' }); } catch (e) { window.scrollTo(0, 0); }
    root.style.scrollBehavior = was;
  }

  function setUnlocked(on) {
    document.body.classList.toggle('lib-unlocked', on);
    gate.hidden = on;
    open.hidden = !on;
  }

  function lock() {
    key = null;
    store(false, null);
    setUnlocked(false);
    showCatalog();
    if (location.hash) history.replaceState(null, '', location.pathname);
    msg.textContent = 'Locked. Enter the password to open the files again.';
  }

  function showCatalog(focusId) {
    current = null;
    reader.hidden = true;
    intro.hidden = false;
    crumbDoc.hidden = true;
    document.title = 'Customer Library | Replicant Repair';
    if (focusId) {
      var link = document.querySelector('.lib-item[data-id="' + focusId + '"]');
      if (link) { link.focus(); return; }
    }
  }

  function addCopyButtons() {
    doc.querySelectorAll('pre').forEach(function (pre) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'lib-copy';
      btn.textContent = 'Copy';
      btn.addEventListener('click', function () {
        var text = pre.querySelector('code') ? pre.querySelector('code').textContent : pre.textContent;
        var done = function () { btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = 'Copy'; }, 1800); };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, function () { btn.textContent = 'Select and copy'; });
        } else {
          btn.textContent = 'Select and copy';
        }
      });
      var wrap = document.createElement('div');
      wrap.className = 'lib-code';
      pre.parentNode.insertBefore(wrap, pre);
      wrap.appendChild(btn);
      wrap.appendChild(pre);
    });
  }

  function pagerLink(id, label) {
    if (!id) return '<span></span>';
    var title = M.titles[id] || '';
    var a = document.createElement('a');
    a.href = '#/' + id;
    a.className = 'lib-pager-link';
    a.innerHTML = '<span class="mono"></span><strong></strong>';
    a.firstChild.textContent = label;
    a.lastChild.textContent = title;
    return a.outerHTML;
  }

  function showDoc(id) {
    var link = document.querySelector('.lib-item[data-id="' + id + '"]');
    if (!link) { showCatalog(); return; }
    if (!key) {
      pendingId = id;
      showCatalog();
      msg.textContent = 'Enter the customer password to open "' + (M.titles[id] || 'this file') + '."';
      pass.focus();
      return;
    }
    fetchBox(link.getAttribute('data-file'))
      .then(function (box) { return decrypt(key, box); })
      .then(function (bytes) {
        var p = JSON.parse(new TextDecoder().decode(bytes));
        current = p;
        doc.innerHTML = p.html;
        addCopyButtons();
        doc.querySelectorAll('a[href^="http"]').forEach(function (a) {
          if (!/declank\.ai/.test(a.hostname)) { a.target = '_blank'; a.rel = 'noopener'; }
        });
        var bits = [p.section, p.time, p.updated ? 'Updated ' + p.updated : ''].filter(Boolean);
        meta.textContent = bits.join(' · ');
        dl.textContent = p.download.type === 'application/zip' ? 'Download folder (.zip)' : 'Download .md';
        pager.innerHTML = pagerLink(p.prev, '← Previous') + pagerLink(p.next, 'Next →');
        crumbDoc.hidden = false;
        crumbDoc.querySelector('[aria-current]').textContent = p.title;
        document.title = p.title + ' | Customer Library | Replicant Repair';
        intro.hidden = true;
        reader.hidden = false;
        jumpToTop();
        doc.focus({ preventScroll: true });
      })
      .catch(function () {
        showCatalog();
        msg.textContent = 'That file wouldn\'t open. Try locking and unlocking again, or email jason@declank.ai.';
        if (gate.hidden) $('lib-all-msg').textContent = msg.textContent;
      });
  }

  function route() {
    var m = location.hash.match(/^#\/([a-z0-9-]+)$/);
    if (m) showDoc(m[1]);
    else showCatalog(current && current.id);
  }

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var btn = $('lib-submit');
    btn.disabled = true;
    msg.textContent = 'Checking…';
    deriveKey(pass.value).then(function (k) {
      return works(k).then(function (ok) {
        btn.disabled = false;
        if (!ok) {
          msg.textContent = 'Access denied. Try again, human.';
          pass.select();
          return;
        }
        key = k;
        pass.value = '';
        msg.textContent = '';
        return crypto.subtle.exportKey('raw', k).then(function (raw) {
          store(false, toB64(raw));
          setUnlocked(true);
          if (pendingId) { var id = pendingId; pendingId = null; location.hash = '#/' + id; route(); }
          else open.querySelector('a, button').focus();
        });
      });
    }).catch(function () {
      btn.disabled = false;
      msg.textContent = 'Something went wrong. Try again, or email jason@declank.ai.';
    });
  });

  $('lib-lock').addEventListener('click', lock);

  $('lib-back').addEventListener('click', function (ev) {
    ev.preventDefault();
    var id = current && current.id;
    history.pushState(null, '', location.pathname);
    showCatalog(id);
  });

  dl.addEventListener('click', function () {
    if (!current) return;
    save(current.download.name, fromB64(current.download.b64), current.download.type);
  });

  $('lib-all').addEventListener('click', function () {
    var note = $('lib-all-msg');
    note.textContent = 'Preparing the download…';
    fetchBox(M.all.file)
      .then(function (box) { return decrypt(key, box); })
      .then(function (bytes) { save(M.all.name, bytes, 'application/zip'); note.textContent = ''; })
      .catch(function () { note.textContent = 'The download didn\'t work. Try again, or email jason@declank.ai.'; });
  });

  window.addEventListener('hashchange', route);

  // Stay unlocked on this device if a key from an earlier visit still works.
  var saved = store(true);
  var ready = saved
    ? crypto.subtle.importKey('raw', fromB64(saved), { name: 'AES-GCM' }, true, ['decrypt'])
        .then(function (k) { return works(k).then(function (ok) { if (ok) { key = k; setUnlocked(true); } else store(false, null); }); })
        .catch(function () { store(false, null); })
    : Promise.resolve();
  ready.then(route);
})();
