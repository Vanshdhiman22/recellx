(() => {
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  for (const toggle of document.querySelectorAll('.bell-toggle')) {
    const checkbox = toggle.querySelector('input');
    const icon = toggle.querySelector('.bell-icon');
    let swing;

    checkbox.addEventListener('click', event => {
      swing?.cancel();
      if (event.detail === 0 || !checkbox.checked || reducedMotion.matches || !icon.animate) return;
      swing = icon.animate(
        [0, -16, 11, -6, 3, 0].map(angle => ({ transform: `rotate(${angle}deg)` })),
        { duration: 530, easing: 'ease-out' },
      );
    });
    reducedMotion.addEventListener('change', () => swing?.cancel());
  }
})();
