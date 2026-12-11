const main = document.querySelector('#main-photo');
const zoom = document.querySelector('#zoom');
if (main && zoom) {
 const thumbnails = [...document.querySelectorAll('[data-photo]')];
 const caption = document.querySelector('[data-current-photo-caption]');
 for (const thumbnail of thumbnails) {
  thumbnail.addEventListener('click', () => {
   main.src = thumbnail.dataset.photo;
   main.alt = thumbnail.getAttribute('aria-label');
   if (caption) caption.textContent = main.alt;
   for (const choice of thumbnails) choice.setAttribute('aria-pressed', String(choice === thumbnail));
  });
 }
 main.parentElement.addEventListener('click', () => {
  const enlarged = zoom.querySelector('img');
  enlarged.src = main.src;
  enlarged.alt = main.alt;
  enlarged.dataset.crop = main.dataset.crop || "";
  zoom.showModal();
 });
}
const listingCurrency=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0});
let snapshot=null, refreshing=false;
const listingContainer=()=>document.querySelector('.home-market')||document.querySelector('[data-catalog-results]');
async function refreshListings(){
 const el=listingContainer();if(!el)return;
 const response=await fetch(location.pathname+location.search,{cache:'no-store'});if(!response.ok)return;
 const doc=new DOMParser().parseFromString(await response.text(),'text/html');
 const replacement=doc.querySelector(el.classList.contains('home-market')?'.home-market':'[data-catalog-results]');
 if(replacement)el.replaceChildren(...replacement.childNodes);
}

async function refreshInventory(){if(document.hidden||refreshing)return;refreshing=true;try{let res=await fetch('/api/availability',{cache:'no-store'});if(!res.ok)return;let stock=await res.json();const next=JSON.stringify(stock);if(snapshot!==null&&snapshot!==next)await refreshListings();snapshot=next;for(let el of document.querySelectorAll('[data-unit]')){const [state,price]=stock[el.dataset.unit]||['removed'];let priceNode=el.querySelector('[data-price]');if(priceNode&&price)priceNode.textContent=listingCurrency.format(price);const order=el.querySelector('.unit-order');if(order&&price){order.dataset.phonePrice=price;updateUnitTotal(order)}let badge=el.querySelector('[data-state]');if(badge&&badge.dataset.last!==state){if(badge.dataset.last)badge.classList.add("changed");badge.dataset.last=state;badge.onanimationend=()=>badge.classList.remove("changed");badge.textContent=({available:'Available',reserved:'Reserved',sold:'Sold out',removed:'Unavailable'})[state]}for(const buy of el.querySelectorAll('[data-buy]'))buy.disabled=state!=='available';const reserve=el.querySelector('[data-reserve]');if(reserve)reserve.hidden=state!=='available';let qty=el.querySelector('[data-quantity]');if(qty)qty.textContent=state==='available'?'1':'0'}}catch{}finally{refreshing=false}}
if(listingContainer()||document.querySelector('[data-unit]')){setInterval(refreshInventory,2500);addEventListener('pageshow',refreshInventory);document.addEventListener('visibilitychange',refreshInventory)}
if(!matchMedia('(prefers-reduced-motion: reduce)').matches){let obs=new IntersectionObserver(entries=>entries.forEach(e=>{if(e.isIntersecting){e.target.classList.add('enter');obs.unobserve(e.target)}}));document.querySelectorAll('.phone-card').forEach(e=>obs.observe(e))}


function readyImage(img){if(img.matches('.phone-card img'))img.dataset.ready='true'}document.querySelectorAll('.phone-card img').forEach(img=>{if(img.complete)readyImage(img)});document.addEventListener('load',e=>{if(e.target instanceof HTMLImageElement)readyImage(e.target)},true);

function updateUnitTotal(order) {
 const extras = [...order.querySelectorAll('[data-charge]:checked')].reduce((sum,box)=>sum+Number(box.dataset.charge),0);
 order.querySelector('[data-order-total]').textContent=listingCurrency.format(Number(order.dataset.phonePrice)+extras);
}
for (const order of document.querySelectorAll('.unit-order')) {
 order.addEventListener('change',()=>updateUnitTotal(order));
 updateUnitTotal(order);
}
