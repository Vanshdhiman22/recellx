const storeCurrency = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
});
for (const phone of document.querySelectorAll('[data-official-phone]')) {
  const image = phone.querySelector('img');
  const finish = phone.querySelector('.official-finish');
  const buttons = phone.querySelectorAll('[data-finish]');
  const price = phone.querySelector('[data-store-price]');
  const inspect = phone.querySelector('.official-card-link');
  const buy = phone.querySelector('.official-buy');
  const unavailable = phone.querySelector('[data-out-of-stock]');
  for (const button of buttons) {
    button.addEventListener('click', () => {
      image.src = button.dataset.image;
      image.alt = button.dataset.alt;
      finish.textContent = button.dataset.finish;
      inspect.href = button.dataset.inspectUrl;
      const hasStock = Boolean(button.dataset.buyUrl);
      price.hidden = buy.hidden = !hasStock;
      unavailable.hidden = hasStock;
      if (hasStock) {
        price.textContent = storeCurrency.format(Number(button.dataset.storeAmount))
          + (button.hasAttribute('data-demo') ? ' · Demo price' : '');
        buy.action = button.dataset.buyUrl;
      } else {
        price.textContent = '';
        buy.removeAttribute('action');
      }
      for (const swatch of buttons) swatch.setAttribute('aria-pressed', swatch === button);
    });
  }
}
