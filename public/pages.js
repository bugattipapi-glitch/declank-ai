// Mobile menu for the inner pages (the homepage uses app.js).
(function () {
  var menu = document.getElementById('menu');
  var links = document.getElementById('nav-links');
  if (!menu || !links) return;
  menu.addEventListener('click', function () {
    var open = links.classList.toggle('open');
    menu.setAttribute('aria-expanded', String(open));
    menu.textContent = open ? 'CLOSE −' : 'MENU +';
  });

  // Mark the menu tab for the page you're on. The longer answers live under the FAQ tab.
  var here = location.pathname.replace(/\.html$/, '').replace(/\/$/, '') || '/';
  if (here.indexOf('/answers') === 0) here = '/faq';
  Array.prototype.forEach.call(links.querySelectorAll('a'), function (a) {
    if (a.host === location.host && !a.hash && a.pathname.replace(/\/$/, '') === here) {
      a.setAttribute('aria-current', 'page');
    }
  });
})();
