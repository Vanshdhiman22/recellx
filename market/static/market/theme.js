(() => {
  const html = document.documentElement;
  function setTheme(value) {
    html.dataset.theme = value;
    const action = value === 'light' ? 'Dark mode' : 'Light mode';
    for (const control of document.querySelectorAll('[data-theme-switch]')) {
      const label = control.querySelector('.theme-switch-label');
      if (label) label.textContent = action;
      else control.textContent = action;
      control.setAttribute('aria-label', action);
      control.title = action;
    }
  }
  let theme = 'light';
  try {
    if (localStorage.getItem('aperture-theme') === 'dark') theme = 'dark';
  } catch {}
  setTheme(theme);
  document.addEventListener('DOMContentLoaded', () => setTheme(html.dataset.theme));
  document.addEventListener('click', event => {
    if (!event.target.closest('[data-theme-switch]')) return;
    const next = html.dataset.theme === 'light' ? 'dark' : 'light';
    setTheme(next);
    try { localStorage.setItem('aperture-theme', next); } catch {}
  });
})();
