(() => {
  const results = document.querySelector('#browse-results');
  const dialog = document.querySelector('.compare-dialog');
  if (!results || !dialog || typeof dialog.showModal !== 'function') return;

  const dock = document.querySelector('.compare-dock');
  const count = dock.querySelector('[data-compare-count]');
  const listing = dock.querySelector('[data-compare-selection]');
  const open = dock.querySelector('[data-compare-open]');
  const status = document.querySelector('[data-compare-status]');
  const content = dialog.querySelector('[data-compare-content]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const selected = new Map();
  let request;

  function updateCards() {
    for (const button of results.querySelectorAll('.compare-toggle')) {
      button.closest('.result-actions').hidden = false;
      button.setAttribute('aria-pressed', String(selected.has(button.dataset.unit)));
    }
  }

  function updateDock(added) {
    const opening = dock.hidden && selected.size > 0;
    dock.hidden = selected.size === 0;
    document.body.classList.toggle('has-comparison', !dock.hidden);
    count.textContent = `${selected.size} of 3 phones selected`;
    status.textContent = count.textContent;
    open.disabled = selected.size < 2;
    listing.replaceChildren();
    for (const [id, label] of selected) {
      const item = document.createElement('li');
      item.textContent = label;
      listing.append(item);
      if (id === added && !opening && !reduced.matches) {
        item.animate?.([{ opacity: .55, transform: 'scale(.94)' }, { opacity: 1, transform: 'none' }],
          { duration: 180, easing: 'cubic-bezier(.23,1,.32,1)' });
      }
    }
    if (opening && !reduced.matches) {
      dock.animate?.([{ opacity: 0, transform: 'translateY(18px)' }, { opacity: 1, transform: 'none' }],
        { duration: 240, easing: 'cubic-bezier(.23,1,.32,1)' });
    }
    updateCards();
  }

  results.addEventListener('click', event => {
    const button = event.target.closest('.compare-toggle');
    if (!button) return;
    const { unit, label } = button.dataset;
    if (selected.has(unit)) {
      selected.delete(unit);
      updateDock();
    } else if (selected.size < 3) {
      selected.set(unit, label);
      updateDock(unit);
    } else {
      status.textContent = '';
      requestAnimationFrame(() => { status.textContent = 'Remove a phone before adding another.'; });
      count.textContent = 'Maximum 3 phones. Remove one to add another.';
    }
  });
  new MutationObserver(updateCards).observe(results, { childList: true });
  dock.querySelector('[data-compare-clear]').addEventListener('click', () => {
    selected.clear();
    updateDock();
    document.querySelector('.browse-form input[type=search]').focus({ preventScroll: true });
  });

  open.addEventListener('click', async () => {
    const url = new URL(document.querySelector('.browse-form').action);
    url.hash = '';
    url.searchParams.set('fragment', 'compare');
    for (const id of selected.keys()) url.searchParams.append('compare', id);
    request = new AbortController();
    const signal = request.signal;
    content.textContent = 'Loading comparison…';
    dialog.showModal();
    try {
      const response = await fetch(url, { signal, cache: 'no-store' });
      if (!response.ok) throw new Error('Comparison unavailable');
      const html = await response.text();
      if (!signal.aborted) content.innerHTML = html;
    } catch {
      if (!signal.aborted) content.textContent = 'Could not load the comparison. Close and try again.';
    }
  });
  dialog.addEventListener('close', () => {
    if (!dialog.open) request?.abort();
  });
  updateCards();
})();
