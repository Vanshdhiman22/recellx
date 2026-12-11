(() => {
  const tracking = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
  for (const control of document.querySelectorAll('.specular-button')) {
    function reset() {
      control.style.removeProperty('--shine-x');
      control.style.removeProperty('--shine-y');
    }
    control.addEventListener('pointermove', event => {
      if (!tracking.matches || event.pointerType !== 'mouse' || control.disabled) return;
      const bounds = control.getBoundingClientRect();
      control.style.setProperty('--shine-x', `${event.clientX - bounds.left}px`);
      control.style.setProperty('--shine-y', `${event.clientY - bounds.top}px`);
    }, { passive: true });
    control.addEventListener('pointerleave', reset);
    tracking.addEventListener('change', reset);
  }
})();
