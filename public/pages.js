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
})();
