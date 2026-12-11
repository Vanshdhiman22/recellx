(() => {
  const results = document.querySelector('#browse-results');
  const status = document.querySelector('[data-wishlist-status]');
  if (!results || !status) return;

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const pending = new Set();

  results.addEventListener('submit', async event => {
    const form = event.target.closest('.wishlist');
    if (!form) return;
    event.preventDefault();
    const action = form.action;
    if (pending.has(action)) return;
    pending.add(action);
    let button = form.querySelector('button');
    const payload = new FormData(form);
    payload.set('intent', button.value);
    button.setAttribute('aria-disabled', 'true');
    status.textContent = '';
    try {
      const response = await fetch(action, {
        method: 'POST',
        headers: { Accept: 'application/json' },
        body: payload,
      });
      if (response.redirected || !response.ok) throw new Error('Wishlist request failed');
      const { saved } = await response.json();
      const current = [...results.querySelectorAll('.wishlist')].find(item => item.action === action);
      if (current) {
        button = current.querySelector('button');
        button.setAttribute('aria-pressed', String(saved));
        button.value = saved ? 'remove' : 'save';
        if (saved && !reduced.matches) {
          button.querySelector('svg').animate?.(
            [{ transform: 'scale(.82)' }, { transform: 'scale(1.28)', offset: .48 }, { transform: 'scale(1)' }],
            { duration: 280, easing: 'cubic-bezier(.23,1,.32,1)' },
          );
        }
      }
      status.textContent = saved ? 'Saved to your wishlist.' : 'Removed from your wishlist.';
    } catch {
      status.textContent = 'Could not update your wishlist. Try again.';
    } finally {
      pending.delete(action);
      button.removeAttribute('aria-disabled');
    }
  });
})();
