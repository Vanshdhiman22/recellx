(() => {
  const form = document.querySelector('.browse-form');
  if (!form) return;

  const results = document.querySelector('#browse-results');
  const status = form.closest('#shop').querySelector('.browse-status');
  const loader = document.querySelector('.browse-loader');
  const errorMessage = document.querySelector('.browse-error');
  const search = form.elements.q;
  const category = form.elements.category;
  const links = document.querySelectorAll('.browse-categories a');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  let controller;
  let delay;

  function urlFor(value) {
    const url = new URL(form.action);
    const params = new URLSearchParams(new FormData(form));
    params.set('q', search.value.trim());
    params.set('category', value);
    url.search = params;
    return url;
  }

  async function browse(pageNumber) {
    clearTimeout(delay);
    controller?.abort();
    const request = new AbortController();
    controller = request;
    const page = urlFor(category.value);
    if (pageNumber) page.searchParams.set('page', pageNumber);
    const endpoint = new URL(page);
    endpoint.searchParams.set('fragment', 'phones');
    results.setAttribute('aria-busy', 'true');
    status.textContent = '';
    errorMessage.hidden = true;
    loader.hidden = true;
    const loadingTimer = setTimeout(() => {
      loader.hidden = false;
      status.textContent = 'Finding phones…';
    }, 250);

    try {
      const response = await fetch(endpoint, { signal: request.signal, cache: 'no-store' });
      if (!response.ok) throw new Error('Results unavailable');
      const html = await response.text();
      if (request.signal.aborted) return;
      results.innerHTML = html;
      for (const link of links) {
        link.href = urlFor(link.dataset.category);
        if (link.dataset.category === category.value) link.setAttribute('aria-current', 'true');
        else link.removeAttribute('aria-current');
      }
      history.replaceState(null, '', page);
      status.textContent = results.querySelector('.result-head :is(h2, h3)').textContent;
      if (!reduce.matches && Element.prototype.animate) {
        results.querySelectorAll('.result-card').forEach((card, i) => card.animate([
          { opacity: .55, transform: 'translateY(8px)' },
          { opacity: 1, transform: 'none' },
        ], { duration: 210, delay: i * 26, easing: 'cubic-bezier(.23,1,.32,1)', fill: 'backwards' }));
      }
    } catch {
      if (!request.signal.aborted) {
        status.textContent = 'Could not load phones. Press Search to try again.';
        errorMessage.textContent = status.textContent;
        errorMessage.hidden = false;
      }
    } finally {
      clearTimeout(loadingTimer);
      if (controller === request) {
        loader.hidden = true;
        results.removeAttribute('aria-busy');
      }
    }
  }

  for (const link of links) {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      category.value = link.dataset.category;
      browse();
    });
  }
  form.addEventListener('submit', event => {
    event.preventDefault();
    browse();
  });
  form.addEventListener('change', event => {
    if (event.target.matches('select')) browse();
  });
  results.addEventListener('click', event => {
    const link = event.target.closest('[data-result-page]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    browse(link.dataset.resultPage);
    document.querySelector('#shop').scrollIntoView();
  });
  search.addEventListener('input', () => {
    controller?.abort();
    clearTimeout(delay);
    delay = setTimeout(browse, 220);
  });
})();
