/* Decorative studio model. Reuses the site's local Three.js loader. */
(() => {
  const host=document.querySelector('.quantum-lock');
  if(!host||!window.WinnowHardware)return;
  const section=host.closest('.quantum'),desktop=matchMedia('(min-width:901px) and (hover:hover) and (pointer:fine)'),reduced=matchMedia('(prefers-reduced-motion:reduce)');
  let visible=false,loading=false,model;
  const canMove=()=>desktop.matches&&!reduced.matches&&!document.body.classList.contains('is-static');
  async function activate(){
    if(!visible||document.hidden||!canMove()||loading||model)return;
    loading=true;
    try{model=await create(await window.WinnowHardware.load());model.sync();}
    catch{host.dataset.render='fallback';}
    finally{loading=false;}
  }
  const visibility=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;sync();},{threshold:.01});
  visibility.observe(host);
  function sync(){model?.sync();activate();}
  desktop.addEventListener('change',sync);reduced.addEventListener('change',sync);
  document.addEventListener('visibilitychange',sync);
  new MutationObserver(sync).observe(document.body,{attributes:true,attributeFilter:['class']});

  function create(T){
    const renderer=new T.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});
    renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.outputColorSpace=T.SRGBColorSpace;
    renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;
    const scene=new T.Scene(),camera=new T.PerspectiveCamera(32,1,.1,1000),lock=new T.Group();
    camera.position.set(0,8,185);camera.lookAt(0,6,0);scene.add(lock);
    // Local studio reflections keep the brass and chrome distinct.
    const room=new T.Scene();room.background=new T.Color(.055,.055,.05);
    for(const [x,y,z,w,h,power] of [[-85,60,100,75,145,4],[100,25,50,30,140,2.5],[5,100,30,150,35,5],[-80,-30,-50,40,80,1.5],[0,10,140,90,85,1.1]]){
      const light=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({color:new T.Color(power,power,power),side:T.DoubleSide}));
      light.position.set(x,y,z);light.lookAt(0,0,0);room.add(light);
    }
    const pmrem=new T.PMREMGenerator(renderer),environment=pmrem.fromScene(room,0,.1,500);scene.environment=environment.texture;
    pmrem.dispose();room.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});
    scene.add(new T.HemisphereLight(0xf3f1e7,0x1b1811,.8));
    const key=new T.DirectionalLight(0xfff8e9,2.4);key.position.set(-50,80,100);scene.add(key);
    const rim=new T.DirectionalLight(0xe7efff,1.6);rim.position.set(60,30,-50);scene.add(rim);
    // Deterministic fine machining grain, shared by the body and its engraving.
    const canvas=document.createElement('canvas');canvas.width=canvas.height=512;
    const ctx=canvas.getContext('2d'),pixels=ctx.createImageData(512,512);let seed=42;
    const random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296;};
    for(let y=0;y<512;y++){const row=183+random()*24;for(let x=0;x<512;x++){const i=(y*512+x)*4,v=row+random()*12;pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=v;pixels.data[i+3]=255;}}
    ctx.putImageData(pixels,0,0);
    const grain=new T.CanvasTexture(canvas);grain.wrapS=grain.wrapT=T.RepeatWrapping;
    grain.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
    const brass=new T.MeshPhysicalMaterial({color:0xd1b670,metalness:.92,roughness:.5,roughnessMap:grain,bumpMap:grain,bumpScale:.025,anisotropy:.35,envMapIntensity:1.25});
    const chrome=new T.MeshStandardMaterial({color:0xe4e7e9,metalness:1,roughness:.14});
    const recess=new T.MeshStandardMaterial({color:0x403822,metalness:.8,roughness:.48});
    const relief=document.createElement('canvas');relief.width=relief.height=1024;
    const reliefCtx=relief.getContext('2d');reliefCtx.drawImage(canvas,0,0,1024,1024);
    const face=document.createElement('canvas');face.width=face.height=1024;
    const faceCtx=face.getContext('2d');faceCtx.fillStyle='#fff';faceCtx.fillRect(0,0,1024,1024);
    reliefCtx.font='bold 160px Georgia, serif';
    const letterSize=160*780/reliefCtx.measureText('Winnow').width;
    for(const c of [reliefCtx,faceCtx]){c.font=`bold ${letterSize}px Georgia, serif`;c.textAlign='center';c.textBaseline='alphabetic';}
    reliefCtx.filter='blur(3px)';reliefCtx.fillStyle='#575757';reliefCtx.fillText('Winnow',512,780);
    faceCtx.fillStyle='#f5f5f5';faceCtx.fillText('Winnow',512,780);
    const reliefMap=new T.CanvasTexture(relief),faceMap=new T.CanvasTexture(face);faceMap.colorSpace=T.SRGBColorSpace;
    const engraved=brass.clone();engraved.map=faceMap;engraved.bumpMap=reliefMap;engraved.bumpScale=1;
    // Bow the broad faces, with small machined bevels at the rim.
    function bodyGeometry(){
      const w=54,h=43,d=18,r=.8,g=new T.BoxGeometry(w,h,d,64,48,16),p=g.attributes.position,n=g.attributes.normal;
      const point=new T.Vector3(),inside=new T.Vector3(),normal=new T.Vector3();
      for(let i=0;i<p.count;i++){
        point.fromBufferAttribute(p,i);inside.set(T.MathUtils.clamp(point.x,-w/2+r,w/2-r),T.MathUtils.clamp(point.y,-h/2+r,h/2-r),T.MathUtils.clamp(point.z,-d/2+r,d/2-r));
        normal.subVectors(point,inside).normalize();point.copy(inside).addScaledVector(normal,r);
        const bow=1+.38*(1-(point.x/(w/2))**2),slope=-.76*point.x/(w/2)**2;
        normal.set(normal.x-point.z*slope*normal.z/bow,normal.y,normal.z/bow).normalize();point.z*=bow;
        p.setXYZ(i,point.x,point.y,point.z);n.setXYZ(i,normal.x,normal.y,normal.z);
      }
      return g;
    }
    function add(geometry,material,x=0,y=0,z=0){const mesh=new T.Mesh(geometry,material);mesh.position.set(x,y,z);lock.add(mesh);return mesh;}
    add(bodyGeometry(),[brass,brass,brass,brass,engraved,brass],0,-10,0);
    class Shackle extends T.Curve{
      getPoint(t,out=new T.Vector3()){
        const d=t*(44+Math.PI*17);
        if(d<22)return out.set(-17,10+d,0);
        if(d<22+Math.PI*17){const a=Math.PI-(d-22)/17;return out.set(17*Math.cos(a),32+17*Math.sin(a),0);}
        return out.set(17,32-(d-22-Math.PI*17),0);
      }
    }
    add(new T.TubeGeometry(new Shackle(),144,3.6,32,false),chrome);
    for(const x of [-17,17]){
      add(new T.CylinderGeometry(4.15,4.15,.25,64),recess,x,11.6,0);
      const seat=add(new T.TorusGeometry(4.05,.15,8,64),brass,x,11.75,0);seat.rotation.x=Math.PI/2;
    }
    lock.position.y=-8;
    const pose={x:.18,y:-.42,z:-.06};lock.rotation.set(pose.x,pose.y,pose.z);
    let targetX=pose.x,targetY=pose.y,frame=0,last=0,lost=false;
    function stop(){cancelAnimationFrame(frame);frame=0;}
    function draw(){if(canMove()&&visible&&!document.hidden&&!lost){renderer.render(scene,camera);host.dataset.render='ready';}}
    function resize(){if(!canMove())return;const {width,height}=host.getBoundingClientRect();if(!width||!height)return;renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();draw();}
    function tick(now){
      frame=0;if(!visible||document.hidden||lost||!canMove())return;
      const blend=1-Math.exp(-Math.min((now-last)/1000,.1)*7);last=now;
      lock.rotation.x+=(targetX-lock.rotation.x)*blend;lock.rotation.y+=(targetY-lock.rotation.y)*blend;draw();
      if(Math.abs(targetX-lock.rotation.x)+Math.abs(targetY-lock.rotation.y)>.0001)frame=requestAnimationFrame(tick);
    }
    function start(){if(!frame&&visible&&!document.hidden&&!lost&&canMove()){last=performance.now();frame=requestAnimationFrame(tick);}}
    function center(){targetX=pose.x;targetY=pose.y;start();}
    function follow(e){
      if(!visible||!canMove()||e.pointerType==='touch')return;
      const r=section.getBoundingClientRect();
      targetX=pose.x+T.MathUtils.clamp((e.clientY-r.top)/r.height*2-1,-1,1)*.12;
      targetY=pose.y+T.MathUtils.clamp((e.clientX-r.left)/r.width*2-1,-1,1)*.25;start();
    }
    section.addEventListener('pointermove',follow,{passive:true});section.addEventListener('pointerleave',center);window.addEventListener('blur',center);
    const resizeObserver=new ResizeObserver(resize);resizeObserver.observe(host);
    renderer.domElement.addEventListener('webglcontextlost',()=>{lost=true;stop();host.dataset.render='fallback';});
    host.appendChild(renderer.domElement);
    return {sync(){stop();if(!canMove()||lost){host.dataset.render='fallback';return;}targetX=pose.x;targetY=pose.y;lock.rotation.set(pose.x,pose.y,pose.z);resize();}};
  }
})();
