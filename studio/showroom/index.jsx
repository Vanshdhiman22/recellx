import React,{useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';

const format = new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0});
const finishes = {Teal:'#6aafa6','Cobalt Violet':'#79749e',Lavender:'#a899bf','Sky Blue':'#9dbacf'};
const previews = [['Graphite','#4d5158'],['Champagne','#c7a875'],['Glacier','#869fbc']];
const views = [['Front',0],['Right',90],['Back',180],['Left',270]];
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
const wrap = degrees => ((degrees % 360) + 360) % 360;

function Inspection({phone}) {
  const original=finishes[phone.colour] || '#9499a4';
  const swatches=[[phone.colour,original],...previews.filter(([name])=>name!==phone.colour)];
  const [finish,setFinish]=useState(swatches[0]),[angle,setAngle]=useState(25);
  const [unavailable,setUnavailable]=useState(false),[dragging,setDragging]=useState(false);
  const [ready,setReady]=useState(false);
  const host=useRef(null), scene=useRef(null), drag=useRef(null), frame=useRef(0);
  const position=useRef(25), selected=useRef(original);
  useEffect(()=>{
    let live=true;
    import('./scene.js').then(({createTurntable})=>{
      if (!live) return;
      scene.current=createTurntable(host.current,phone.model,selected.current);
      scene.current.rotate(position.current);
      setReady(true);
    }).catch(()=>{if(live)setUnavailable(true)});
    return ()=>{live=false;cancelAnimationFrame(frame.current);scene.current?.dispose();scene.current=null};
  },[phone.model]);
  function update(degrees) {
    position.current=degrees;
    scene.current?.rotate(degrees);
    setAngle(Math.round(wrap(degrees)) % 360);
  }
  function goTo(degrees) {
    cancelAnimationFrame(frame.current);
    const start=position.current, delta=wrap(degrees-start+180)-180;
    if (reduceMotion.matches) return update(start+delta);
    let began;
    function step(time) {
      began ??= time;
      const progress=Math.min(1,(time-began)/300);
      update(start+delta*(1-(1-progress)**3));
      if(progress<1) frame.current=requestAnimationFrame(step);
    }
    frame.current=requestAnimationFrame(step);
  }
  function pointerDown(event) {
    if (!ready || !event.isPrimary || event.button!==0) return;
    cancelAnimationFrame(frame.current);
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current={x:event.clientX,start:position.current};
    setDragging(true);
  }
  function pointerMove(event) {
    if (drag.current) update(drag.current.start+(event.clientX-drag.current.x)*1.3);
  }
  function release() {drag.current=null;setDragging(false)}
  function chooseFinish(option) {
    selected.current=option[1];
    scene.current?.finish(option[1],!reduceMotion.matches);
    setFinish(option);
  }
  return <div className="inspection-layout">
    <div className="stage-control" data-dragging={dragging} onPointerDown={pointerDown}
      onPointerMove={pointerMove} onLostPointerCapture={release} onPointerUp={release} onPointerCancel={release}>
      {ready && <div className="showroom-ring" aria-hidden="true"><div className="showroom-ring-orbit" style={{transform:`rotate(${angle}deg)`}}><i/></div></div>}
      <div ref={host} className="webgl-handset" aria-hidden="true"/>
      {!ready && phone.cover && <img className="turntable-fallback" src={phone.cover} alt={`${phone.model} in ${phone.colour}`}/>}
    </div>
    <div className="inspection-controls">
      <p className="inspection-hint">{unavailable ? 'Showing the listing photo. 3D preview is unavailable on this device.' : ready ? 'Drag the ring or choose an angle.' : 'Loading 3D preview…'}</p>
      {ready && <>
        <label className="angle-control">Rotation <output>{angle}°</output>
          <input aria-label="Rotate phone" type="range" min="0" max="359" value={angle}
            onChange={event=>{cancelAnimationFrame(frame.current);update(Number(event.target.value))}}/>
        </label>
        <div className="angle-presets" aria-label="Phone angles">
          {views.map(([name,degrees])=><button key={name} type="button" aria-pressed={angle===degrees} onClick={()=>goTo(degrees)}>{name}</button>)}
        </div>
        <fieldset className="preview-finishes">
          <legend>Preview finish <strong>{finish[0]}</strong></legend>
          {swatches.map(option=><button key={option[0]} type="button" aria-pressed={finish[0]===option[0]}
            aria-label={`Preview ${option[0]}`} style={{'--swatch':option[1]}} onClick={()=>chooseFinish(option)}/>)}
        </fieldset>
      </>}
      <p className="finish-note">Illustrative 3D model. This listing is for <strong>{phone.colour}</strong>.</p>
    </div>
  </div>;
}
function Showroom({phones}) {
  const [unit,setUnit]=useState(phones[0].unit);
  const phone=phones.find(item=>item.unit===unit);
  return <>
    <div className="showroom-heading">
      <div><h1>Explore new phones</h1><p>Turn a handset to see its frame, cameras and display.</p></div>
      <label>Choose a phone<select value={unit} onChange={event=>setUnit(event.target.value)}>
        {phones.map(item=><option key={item.unit} value={item.unit}>{item.model} · {item.storage}</option>)}
      </select></label>
    </div>
    <Inspection key={unit} phone={phone}/>
    <div className="showroom-listing">
      <div><strong>{phone.model}</strong><p>{phone.storage} · {phone.colour}{phone.demo && ' · Demo listing'}</p></div>
      <span>{format.format(phone.price)}</span>
      <a className="action" href={`/phones/${encodeURIComponent(phone.unit)}/`}>View this phone</a>
      <a href="/catalog/">All new phones</a>
    </div>
  </>;
}

const phones=JSON.parse(document.getElementById('showroom-data').textContent);
if (phones.length) createRoot(document.getElementById('phone-turntable')).render(<Showroom phones={phones}/>);
