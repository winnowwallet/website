// Every page family includes this script through the shared header.
(() => {
  const menu = document.querySelector('.site-menu');
  if (!menu) return;

  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu.open) {
      menu.open = false;
      menu.querySelector('summary').focus();
    }
  });
  document.addEventListener('click', event => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });

  // Compare resolved routes so nested posts and local previews work too.
  const route = path => path.replace(/\/index\.html$/, '/').replace(/\.html$/, '')
    .replace(/\/$/, '').replace(/\/wallet-architecture$/, '/architecture');
  function highlight() {
    const here = route(location.pathname);
    for (const link of menu.querySelectorAll('.menu-panel a')) {
      const url = new URL(link.href);
      if (url.origin !== location.origin) continue;
      const target = route(url.pathname);
      const current = url.hash
        ? (here === target && location.hash === url.hash) || here === target + '/evidence'
        : here === target || here.startsWith(target + '/');
      if (current) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  }
  highlight();
  window.addEventListener('hashchange', highlight);
})();
