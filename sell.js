const el = id => document.getElementById(id);
const data = {};
let index = 0;
let generation = 0;
let quote = null;
let receiptId = crypto.randomUUID();
const phone = () => catalog.find(item => item.unit === data.unit);
const isFold = () => /Fold|Flip/.test(phone()?.name || '');
const names = {brand:'Brand',unit:'Model',memory:'Storage',screen:'Display',cover:'Cover display',battery:'Battery',charge:'Charging',bodyGrade:'Body',hinge:'Hinge',working:'Function',access:'Accessories',estimate:'Estimate',pickup:'Pickup'};
const questions = {
  brand:'Which brand is your phone?',unit:'Choose your model',memory:'Which storage variant do you own?',
  screen:'How is the display?',cover:'How is the cover display?',battery:'How is the battery?',
  charge:'Does your phone charge reliably?',bodyGrade:'What condition is the body in?',hinge:'How does the hinge feel?',
  working:'Does everything work?',access:'What comes with your phone?',estimate:'Your demo estimate',pickup:'Choose a demo pickup'
};
function steps() {
  return ['brand','unit','memory','screen',...(isFold()?['cover']:[]),'battery','charge','bodyGrade',...(isFold()?['hinge']:[]),'working','access','estimate',...(publicDemo?[]:['pickup'])];
}
function node(tag, text, cls) {
  const n=document.createElement(tag);
  if(text) n.textContent=text;
  if(cls) n.className=cls;
  return n;
}
function photo(p) {const img=node('img');img.alt='';img.src='/images/'+encodeURIComponent(p.unit)+'.webp';return img}
function options(key) {
  if(key==='brand') return [...new Set(catalog.map(p=>p.type))].map(b=>[b,b]);
  if(key==='unit') return catalog.filter(p=>p.type===data.brand).map(p=>[p.unit,p.name]);
  if(key==='memory' && !['iPhone 16','Galaxy Z Flip7'].includes(phone().name)) return config.memory.filter(([v])=>v!=='128');
  return config[key==='battery'?(data.brand==='Apple'?'appleBattery':'samsungBattery'):key==='cover'?'screen':key];
}
function move(to) {index=to;render();el('title').focus();window.scrollTo(0,0)}
function select(key,value) {
  if(data[key]!==value){
    if(key==='brand'||key==='unit') for(const field of Object.keys(data)) if(field!=='brand') delete data[field];
    data[key]=value;quote=null;receiptId=crypto.randomUUID();
  }
  if(key==='brand'||key==='unit') return move(index+1);
  for(const b of el('content').querySelectorAll('.choice')) b.setAttribute('aria-pressed',String(b.value===value));
  el('next').disabled=false;
}
function choices(key) {
  const grid=node('div',null,'choices');
  const all=options(key);
  function populate(query=''){
    grid.replaceChildren();
    for(const [value,label] of all.filter(([,label])=>label.toLowerCase().includes(query.toLowerCase().trim()))){
      const b=node('button',null,'choice '+key);b.type='button';b.value=value;
      if(key==='unit') b.append(photo(catalog.find(p=>p.unit===value)));
      b.append(node('span',label));
      if(key==='brand') b.append(node('small',catalog.filter(p=>p.type===value).length+' models →'));
      b.setAttribute('aria-pressed',String(data[key]===value));b.onclick=()=>select(key,value);grid.append(b);
    }
    if(!grid.childElementCount)grid.append(node('p','No matching models. Try another search.'));
  }
  if(key==='unit'){
    const label=node('label','Search models');const input=node('input');input.type='search';input.placeholder='Enter a model name';input.oninput=()=>populate(input.value);label.append(input);el('content').append(label);
  }
  populate();el('content').append(grid);
}
async function post(path,payload){
  const token=document.cookie.split('; ').find(v=>v.startsWith('csrftoken='))?.slice(10);
  const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':token||''},body:JSON.stringify(payload)});
  if(!res.ok)throw Error('Could not complete this request. Please try again.');
  return res.json();
}
function answers(){const {brand,...rest}=data;return rest}
const money=n=>'₹'+n.toLocaleString('en-IN');
function price(q){return q.low===q.high?money(q.low):money(q.low)+' – '+money(q.high)}
async function estimate(){
  const ticket=generation,area=el('content');area.setAttribute('aria-live','polite');area.textContent='Calculating…';
  try{
    const result=await post('/api/quote',answers());if(ticket!==generation)return;
    quote=result;area.replaceChildren(node('strong',price(result),'estimate'),node('p',result.unchecked?'Unchecked items widen this range.':'Based on your selected condition.'));
    area.append(node('p','Final value depends on physical inspection and store terms.'));
    if(upgrade){
      const low=Math.max(0,upgrade.price-result.high),high=Math.max(0,upgrade.price-result.low);
      area.append(node('h2',upgrade.model),node('p','Store price '+money(upgrade.price)),node('strong','Approximate payable '+price({low,high})));
    }
    const enquiry=node('a',upgrade?'Arrange exchange inspection':'Upload a photo & arrange inspection');
    enquiry.href=upgrade?'/store/request/exchange/?unit='+encodeURIComponent(upgrade.unit):'/store/request/sell/';
    area.append(enquiry);
    el('next').disabled=false;
  }catch(e){if(ticket!==generation)return;area.textContent=e.message;const retry=node('button','Retry estimate','retry');retry.onclick=estimate;area.append(retry)}
}
function pickup(){
  const form=node('form'),date=node('input'),slot=node('select'),save=node('button','Save demo pickup','retry'),status=node('p');
  const tomorrow=new Date();tomorrow.setDate(tomorrow.getDate()+1);
  date.type='date';date.min=date.value=[tomorrow.getFullYear(),String(tomorrow.getMonth()+1).padStart(2,'0'),String(tomorrow.getDate()).padStart(2,'0')].join('-');date.required=true;
  for(const [val,label] of config.slot)slot.add(new Option(label,val));
  for(const [label,field] of [['Pickup date',date],['Time window',slot]]){const wrap=node('label',label);wrap.append(field);form.append(wrap)}
  form.onchange=()=>{receiptId=crypto.randomUUID()};status.setAttribute('role','status');form.append(save,status);el('content').append(form);
  form.onsubmit=async e=>{e.preventDefault();save.disabled=true;
    try{const r=await post('/api/requests',{id:receiptId,answers:answers(),date:date.value,slot:slot.value});form.replaceChildren(node('p','Demo pickup saved for '+r.date+'. Reference '+r.id+'. No courier will be dispatched.'))}
    catch(err){status.textContent=err.message;save.disabled=false}};
}
function render(){
  generation++;const sequence=steps(),key=sequence[index],p=phone();
  el('content').replaceChildren();el('content').removeAttribute('aria-live');
  const firstCheck=sequence.indexOf('screen'),endChecks=sequence.indexOf('estimate');
  const stage=index<firstCheck?'Phone':index<endChecks?'Condition':'Estimate';
  el('count').textContent='Phone / Condition / Estimate · '+(stage==='Condition'?'Condition check '+(index-firstCheck+1)+' of '+(endChecks-firstCheck):stage==='Phone'?'Choose your phone':stage);

  el('progress').style.width=((index+1)/sequence.length*100)+'%';
  el('title').textContent=key==='unit'?'Choose your '+data.brand+' model':questions[key];
  const hints={brand:'Select the maker of the phone you want to sell.',unit:'Select your phone to see its storage options.',memory:'Check the capacity in your phone’s settings.',screen:isFold()?'Check the inner screen for lines, cracks and missed touches.':'Check for cracks, lines and missed touches.',cover:'Check the outer screen with the phone folded.',battery:data.brand==='Apple'?'Open Settings → Battery → Battery Health and check Maximum Capacity.':'Think about how long a full charge lasts on a typical day.',estimate:'Indicative trade-in value for the phone and answers you selected.',pickup:'Choose a future date for your demo request.'};
  el('hint').textContent=hints[key]||'Choose the answer that best describes your phone.';
  el('device').hidden=!p||index<2;
  if(p){el('device-photo').src=photo(p).src;el('device-name').textContent=p.name;el('device-memory').textContent=data.memory?data.memory+' GB':''}
  const trail=el('trail');trail.replaceChildren();
  const home=node('a','ReCellx');home.href='/';trail.append(home);
  for(const [i,label] of [[0,'Sell phone'],[1,data.brand],[2,p?.name]]){
    if(!label||i>index)continue;trail.append(node('span','›'));
    const crumb=node(i<index?'button':'span',label);if(i<index)crumb.onclick=()=>move(i);trail.append(crumb);
  }
  el('back').hidden=index===0;el('next').hidden=['brand','unit','pickup'].includes(key)||(key==='estimate'&&publicDemo);
  el('next').disabled=!data[key];el('next').textContent=key==='access'?'See my estimate →':key==='estimate'?'Choose pickup →':'Next →';
  if(key==='estimate')estimate();else if(key==='pickup')pickup();else choices(key);
}
el('back').onclick=()=>move(index-1);el('next').onclick=()=>move(index+1);render();
