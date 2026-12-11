const panel=document.querySelector('#browser-alerts');
if(panel){
 const message=panel.querySelector('output');
 async function send(data){
  const res=await fetch('/api/push-enrollment/',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},body:JSON.stringify(data)});
  if(!res.ok)throw new Error((await res.json()).error);
 }
 panel.onclick=async event=>{
  if(!event.target.matches('button'))return;
  try{
   if(!('serviceWorker' in navigator)||!('PushManager' in window))throw new Error('This browser does not support web push.');
   if(event.target.dataset.action==='remove'){
    await send({remove:true});
    const registration=await navigator.serviceWorker.getRegistration('/');
    const sub=await registration?.pushManager.getSubscription();if(sub)await sub.unsubscribe();
    message.textContent='Browser alerts disabled.';return;
   }
   const pub=panel.dataset.key;
   if(!pub)throw new Error('The store has not configured a public web push key.');
   if(await Notification.requestPermission()!=='granted')throw new Error('Browser permission was not granted.');
   await navigator.serviceWorker.register('/stock-alert-worker.js');
   const registration=await navigator.serviceWorker.ready;
   const bytes=Uint8Array.from(atob(pub.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
   const sub=await registration.pushManager.getSubscription()||await registration.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:bytes});
   await send(sub.toJSON());message.textContent='This browser is enrolled.';
  }catch(error){message.textContent=error.message}
 };
}
