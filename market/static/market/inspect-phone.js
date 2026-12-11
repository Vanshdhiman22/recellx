const zoom = document.querySelector('.inspect-zoom');
document.querySelector('[data-open-inspect]').addEventListener('click', () => zoom.showModal());

const order = document.querySelector('.inspect-order');
if (order) {
  const money = new Intl.NumberFormat('en-IN', {
    style: 'currency', currency: 'INR', maximumFractionDigits: 0,
  });
  const base = Number(order.dataset.phonePrice);
  const charges = [...order.querySelectorAll('[data-charge]')];
  order.querySelector('[data-base-price]').textContent = money.format(base);
  document.querySelector('[data-inspect-price]').textContent = money.format(base);
  function updateTotal() {
    const total = charges.reduce((amount, checkbox) => (
      amount + (checkbox.checked ? Number(checkbox.dataset.charge) : 0)
    ), base);
    for (const el of order.querySelectorAll('[data-order-total],[data-bar-total]')) el.textContent = money.format(total);
  }
  order.addEventListener('change', updateTotal);
  updateTotal();
}
