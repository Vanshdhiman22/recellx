self.addEventListener('push',event=>{
  if(!event.data)return;
  const msg=event.data.json();
  const unit=new URL(msg.url,self.location.origin);
  if(unit.origin!==self.location.origin||!unit.pathname.startsWith('/phones/'))return;
  event.waitUntil(self.registration.showNotification(msg.title,{body:msg.body,image:msg.image,tag:'stock-'+msg.unit,data:{url:unit.href}}));
});
self.addEventListener('notificationclick',event=>{
  event.notification.close();
  const url=new URL(event.notification.data.url,self.location.origin);
  if(url.origin===self.location.origin)event.waitUntil(clients.openWindow(url.href));
});
