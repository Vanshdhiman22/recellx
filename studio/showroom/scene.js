import * as T from 'three';

function rounded(width, height, radius) {
  const x = width / 2, y = height / 2, r = radius, s = new T.Shape();
  s.moveTo(-x + r, -y);
  s.lineTo(x - r, -y); s.quadraticCurveTo(x, -y, x, -y + r);
  s.lineTo(x, y - r); s.quadraticCurveTo(x, y, x - r, y);
  s.lineTo(-x + r, y); s.quadraticCurveTo(-x, y, -x, y - r);
  s.lineTo(-x, -y + r); s.quadraticCurveTo(-x, -y, -x + r, -y);
  return s;
}

export function createTurntable(host, model, finish) {
  const renderer = new T.WebGLRenderer({alpha:true, antialias:true, powerPreference:'low-power'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setClearColor(0x000000, 0);
  host.append(renderer.domElement);
  const camera = new T.PerspectiveCamera(31, 1, 0.1, 30);
  const scene = new T.Scene();
  const phone = new T.Group();
  scene.add(phone);
  const ultra = /Ultra/i.test(model);
  const apple = /iPhone/i.test(model);
  const width = ultra ? 1.36 : 1.28, height = 2.62, radius = ultra ? .12 : .18;
  const frame = new T.MeshStandardMaterial({color: finish, metalness:.55, roughness:.3});
  const back = new T.MeshStandardMaterial({color: finish, metalness:.12, roughness:.38});
  const glass = new T.MeshStandardMaterial({color:0x121319, metalness:.2, roughness:.23});
  const lens = new T.MeshStandardMaterial({color:0x171523, metalness:.35, roughness:.17});
  const rim = new T.MeshStandardMaterial({color:0xaaa49c, metalness:.68, roughness:.23});
  function mesh(geometry, material, x=0,y=0,z=0) {
    const object = new T.Mesh(geometry, material);
    object.position.set(x,y,z);
    phone.add(object);
    return object;
  }
  const body = new T.ExtrudeGeometry(rounded(width,height,radius), {
    depth:.115, bevelEnabled:true, bevelSize:.022, bevelThickness:.022, bevelSegments:3, steps:1,
  });
  mesh(body,frame,0,0,-.0575);
  function face(w,h,r,material,z,x=0,y=0) {
    return mesh(new T.ShapeGeometry(rounded(w,h,r)),material,x,y,z);
  }
  face(width-.02,height-.02,radius,back,-.082).rotation.y = Math.PI;
  face(width-.025,height-.025,radius,glass,.082);
  const display = new T.ShaderMaterial({
    vertexShader: 'varying vec2 p; void main(){p=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'varying vec2 p; void main(){float band=exp(-pow((p.x+.3*sin(4.*p.y)-.12)*2.3,2.));vec3 c=mix(vec3(.06,.08,.18),vec3(.43,.29,.69),band);c+=vec3(.46,.24,.16)*smoothstep(.3,1.2,p.y)*band;gl_FragColor=vec4(c,1.);}',
  });
  face(width-.095,height-.095,radius-.025,display,.085);
  face(apple?.36:.095,.082,.039,glass,.089,0,height/2-.18);
  if (apple) face(.40,.69,.13,back,-.107,width*.27,height*.30).rotation.y = Math.PI;
  const lensLayout = ultra ? [[.39,.87],[.39,.51],[.39,.15],[.04,.63],[.04,.32]] : [[.36,.92],[.36,.64]];
  for (const [x,y] of lensLayout) {
    const size = ultra && x < .1 ? .079 : .122;
    const ring = mesh(new T.CylinderGeometry(size,size,.048,32),rim,x,y,-.116);
    ring.rotation.x=Math.PI/2;
    const optic=mesh(new T.CylinderGeometry(size*.78,size*.78,.018,32),lens,x,y,-.148);
    optic.rotation.x=Math.PI/2;
  }
  mesh(new T.BoxGeometry(.022,.30,.055),rim,width/2+.021,.35);
  mesh(new T.BoxGeometry(.022,.15,.055),rim,-width/2-.021,.54);
  scene.add(new T.HemisphereLight(0xfff3d6,0x4f4264,2.4));
  for(const [colour, power, position] of [[0xffe6bb,3.2,[-3,5,5]],[0xad9bff,2.4,[4,1,-4]]]) {
    const light=new T.DirectionalLight(colour,power); light.position.set(...position); scene.add(light);
  }
  const draw=()=>renderer.render(scene,camera);
  const observer = new ResizeObserver(() => {
    const width=host.clientWidth,height=host.clientHeight;
    if(!width || !height) return;
    renderer.setSize(width,height,false);
    camera.position.set(0,.23,width/height<.68?7.0:6.15);
    camera.lookAt(0,0,0);
    camera.aspect=width/height;
    camera.updateProjectionMatrix();
    draw();
  });
  observer.observe(host);
  let tintFrame=0;
  return {
    rotate(degrees) { phone.rotation.set(.11,-degrees*Math.PI/180,-.07); draw(); },
    finish(colour, animate) {
      cancelAnimationFrame(tintFrame);
      const start=frame.color.clone(), target=new T.Color(colour);
      if (!animate) { frame.color.copy(target); back.color.copy(target); draw(); return; }
      let began;
      function step(time) {
        began ??= time;
        const progress=Math.min(1,(time-began)/240);
        frame.color.lerpColors(start,target,1-(1-progress)**3);
        back.color.copy(frame.color);
        draw();
        if(progress<1) tintFrame=requestAnimationFrame(step);
      }
      tintFrame=requestAnimationFrame(step);
    },
    dispose() {
      cancelAnimationFrame(tintFrame);
      observer.disconnect();
      const materials=new Set([frame,back,glass,lens,rim,display]);
      phone.children.forEach(object=>object.geometry.dispose());
      materials.forEach(material=>material.dispose());
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
