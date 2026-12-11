'use client';
import {useEffect,useRef,useState} from 'react';
import {motion,useReducedMotion} from 'framer-motion';
import gsap from 'gsap';
import type * as Three from 'three';
type Unit={unit:string;model:string;brand:string;colour:string;price:number;storage:string;state:string;cover:string};
export default function Studio(){
 const [phone,setPhone]=useState<Unit|null>(null),[error,setError]=useState(''),[fallback,setFallback]=useState(false),[menu,setMenu]=useState(false);
 const surface=useRef<HTMLDivElement>(null),title=useRef<HTMLHeadingElement>(null),rotate=useRef<(delta:number)=>void>(()=>{});const reduced=useReducedMotion();
 useEffect(()=>{const ac=new AbortController(),unit=new URLSearchParams(location.search).get('unit')||'';
 fetch('/api/studio/?unit='+encodeURIComponent(unit),{signal:ac.signal}).then(async r=>{if(!r.ok)throw Error('This listing is unavailable.');setPhone(await r.json())}).catch(e=>{if(!ac.signal.aborted)setError(e.message)});return()=>ac.abort()},[]);
 useEffect(()=>{if(!phone||!surface.current)return;const host=surface.current;let disposed=false,cleanup=()=>{};
 if(!reduced&&title.current)gsap.fromTo(title.current,{y:18,opacity:0},{y:0,opacity:1,duration:.46,ease:'power3.out'});
 (async()=>{try{const T=await import('three');if(disposed)return;
 const renderer=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'});renderer.setPixelRatio(Math.min(devicePixelRatio,2));host.appendChild(renderer.domElement);
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(33,1,.1,40);camera.position.set(0,.2,7.4);camera.lookAt(0,0,0);
 const group=new T.Group();scene.add(group);
 const hardware=/Fold|Flip/.test(phone.model),width=hardware&&phone.model.includes('Fold')?1.85:1.30,height=2.68,depth=.13;
 const tone:Record<string,number>={'Lavender':0xb4a8cb,'Cobalt Violet':0x827eac,'Blue Shadow':0x546b8a,'Sky Blue':0xa6c7de,'Teal':0x79c4bb};
 const parts:Three.Material[]=[],meshes:Three.BufferGeometry[]=[];
 function part(geo:Three.BufferGeometry,color:number,metal:number,rough:number,x:number,y:number,z:number){const m=new T.MeshStandardMaterial({color,metalness:metal,roughness:rough});parts.push(m);meshes.push(geo);const o=new T.Mesh(geo,m);o.position.set(x,y,z);group.add(o);return o}
 function plate(w:number,h:number,r:number,d:number){const s=new T.Shape();s.moveTo(-w/2+r,-h/2);s.lineTo(w/2-r,-h/2);s.quadraticCurveTo(w/2,-h/2,w/2,-h/2+r);s.lineTo(w/2,h/2-r);s.quadraticCurveTo(w/2,h/2,w/2-r,h/2);s.lineTo(-w/2+r,h/2);s.quadraticCurveTo(-w/2,h/2,-w/2,h/2-r);s.lineTo(-w/2,-h/2+r);s.quadraticCurveTo(-w/2,-h/2,-w/2+r,-h/2);return new T.ExtrudeGeometry(s,{depth:d,bevelEnabled:true,bevelThickness:.013,bevelSize:.014,bevelSegments:3,curveSegments:12})}
 part(plate(width,height,.17,depth),tone[phone.colour]??0x9caabb,.45,.32,0,0,-depth/2);
 part(plate(width-.06,height-.06,.15,.013),0x17232f,.35,.18,0,0,-depth/2-.028);
 const lenses=phone.model.includes('Air')?1:phone.model.includes('Ultra')?4:phone.model.includes('Fold')?3:2;
 for(let i=0;i<lenses;i++){const x=-width*.32+(i===3?.26:0),y=height*.36-(i%3)*.24;
 for(const [rad,col,z] of [[.112,0x747882,.10],[.083,0x101729,.129],[.030,0x354657,.145]]){const lens=part(new T.CylinderGeometry(rad,rad,.025,32),col,.35,.16,x,y,z);lens.rotation.x=Math.PI/2}}
 if(hardware){const horizontal=phone.model.includes('Flip');part(new T.BoxGeometry(horizontal?width:.014,horizontal?.017:height,.018),0x4b4f59,.5,.4,0,0,.081)}
 part(new T.BoxGeometry(.034,.31,.055),0xadb6c6,.6,.3,width/2+.013,.41,0);
 scene.add(new T.HemisphereLight(0xf2f6ff,0x576170,2.5));const light=new T.DirectionalLight(0xffffff,3.2);light.position.set(-3,4,5);scene.add(light);const rim=new T.DirectionalLight(0xabc9ff,2);rim.position.set(4,0,-3);scene.add(rim);
 group.rotation.set(.13,-.45,-.08);const draw=()=>renderer.render(scene,camera);
 const resize=new ResizeObserver(()=>{renderer.setSize(host.clientWidth,host.clientHeight,false);camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix();draw()});resize.observe(host);
 let x=0,drag=false;const down=(e:PointerEvent)=>{drag=true;x=e.clientX;host.setPointerCapture(e.pointerId);gsap.killTweensOf(group.rotation)};
 rotate.current=(delta)=>{group.rotation.y+=delta;draw()};
 const move=(e:PointerEvent)=>{if(drag){rotate.current((e.clientX-x)*.013);x=e.clientX}};const up=()=>{drag=false};
 host.addEventListener('pointerdown',down);host.addEventListener('pointermove',move);host.addEventListener('pointerup',up);host.addEventListener('pointercancel',up);
 if(!reduced)gsap.from(group.rotation,{y:-1.05,duration:.85,ease:'power3.out',onUpdate:draw});draw();
 cleanup=()=>{resize.disconnect();host.removeEventListener('pointerdown',down);host.removeEventListener('pointermove',move);host.removeEventListener('pointerup',up);host.removeEventListener('pointercancel',up);gsap.killTweensOf(group.rotation);parts.forEach(m=>m.dispose());meshes.forEach(g=>g.dispose());renderer.dispose();renderer.domElement.remove();rotate.current=()=>{}}
 }catch{if(!disposed)setFallback(true)}})();return()=>{disposed=true;cleanup()}},[phone,reduced]);
 return <main className="max-w-5xl mx-auto p-5 md:p-10"><header className="flex items-center justify-between py-3 border-b border-slate-700"><a href="/" className="tracking-widest font-bold">ReCellx</a><button className="studio-btn" aria-expanded={menu} onClick={()=>setMenu(!menu)}>Menu</button></header>{menu&&<motion.nav initial={reduced?false:{opacity:0,y:-8}} animate={{opacity:1,y:0}} className="flex gap-5 py-4"><a href="/catalog/">Catalog</a><a href="/sell">Sell</a><a href="/preferences/">Stock alerts</a></motion.nav>}
 {error?<p className="py-8">{error} <a href="/catalog/">Browse phones</a></p>:!phone?<div className="loading mt-8" aria-label="Loading handset" role="status"/>:<><p className="mt-8 text-blue-300 tracking-widest text-xs uppercase">Handset studio · {phone.unit}</p><h1 ref={title} className="text-4xl md:text-6xl font-semibold my-3">{phone.model}</h1><p className="text-slate-300 mb-4">{phone.storage} · {phone.colour} · ₹{phone.price.toLocaleString('en-IN')}</p><div ref={surface} className="viewer" role="img" aria-label={'Interactive shape illustration of '+phone.model}>{fallback&&<img src={phone.cover} alt={phone.model}/>}</div><div className="flex flex-wrap items-center gap-3 py-4">{!fallback&&<><button className="studio-btn" onClick={()=>rotate.current(-.45)}>Rotate left</button><button className="studio-btn" onClick={()=>rotate.current(.45)}>Rotate right</button></>}<a href={'/phones/'+phone.unit+'/'}>View unit photos and condition →</a></div><small>{fallback?'Model photograph':'Illustrative 3D form · Drag horizontally to rotate. Condition and wear are documented in the listing.'}</small></>}</main>
}
