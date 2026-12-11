(() => {
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  if (motion.matches || document.hidden) return;

  const reloaded = performance.getEntriesByType('navigation')[0]?.type === 'reload';
  if (!reloaded) {
    if (location.hash || location.search) return;
    try {
      const key = 'recellx-welcome-seen';
      if (sessionStorage.getItem(key)) return;
      sessionStorage.setItem(key, '1');
    } catch {
      return;
    }
  }

  const root = document.documentElement;
  root.dataset.welcome = '';
  const safety = setTimeout(finish, 3250);

  function finish() {
    clearTimeout(safety);
    delete root.dataset.welcome;
    document.removeEventListener('keydown', skipOnKeyboard);
    motion.removeEventListener('change', finish);
  }

  function skipOnKeyboard(event) {
    if (event.key === 'Escape' || event.key === 'Tab') finish();
  }

  document.addEventListener('DOMContentLoaded', () => {
    const intro = document.querySelector('.welcome-intro');
    intro.addEventListener('animationend', event => {
      if (event.animationName === 'intro-finish') finish();
    });
  }, { once: true });

  document.addEventListener('keydown', skipOnKeyboard);
  motion.addEventListener('change', finish, { once: true });
})();
