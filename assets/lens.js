// A single source-to-screen transform for original pixels, tracked points, and markup.
// No default typography, transition system or scene order. All time comes from the host.
globalThis.EvidenceLens=(()=>{
  const read=async src=>{
    const image=new Image();
    image.src=src;
    await image.decode();
    if(!image.naturalWidth)throw Error('无法解码 '+src);
    return image;
  };
  const preload=async map=>Object.fromEntries(await Promise.all(
    Object.entries(map).map(async ([k,src])=>[k,await read(src)])));
  function placement(image,{x,y,w,h,focus=[.5,.5],zoom=1,fit='cover'}){
    const iw=image.naturalWidth||image.width, ih=image.naturalHeight||image.height;
    if(![x,y,w,h,iw,ih,zoom,...focus].every(Number.isFinite)||Math.min(w,h,iw,ih,zoom)<=0)
      throw Error('图片未载入或构图参数无效');
    const s=(fit==='contain'?Math.min:Math.max)(w/iw,h/ih)*zoom;
    const place=(c,len,n,f)=>c+(len>=n?(len-n)/2:Math.max(len-n,Math.min(0,len/2-n*f)));
    const W=iw*s,H=ih*s,X=place(x,w,W,focus[0]),Y=place(y,h,H,focus[1]);
    const point=(u,v)=>[X+W*u,Y+H*v];
    const rect=b=>({x:X+b.x*W,y:Y+b.y*H,w:b.w*W,h:b.h*H});
    const visible=b=>{let q=rect(b);return q.x>=x-.01&&q.y>=y-.01&&q.x+q.w<=x+w+.01&&q.y+q.h<=y+h+.01};
    return {X,Y,W,H,scale:s,point,rect,visible,draw(c,after){
      c.save();
      try {
        c.beginPath();c.rect(x,y,w,h);c.clip();c.drawImage(image,X,Y,W,H);
        if(after)after(c,{point,rect,visible});
      }finally{c.restore()}
    }};
  }
  // Reveal in actual line order. A wide line takes longer than a short one.
  function mark(c,tx,boxes,fraction,color='#ffd348',style='wash'){
    if(!boxes?.length||!Number.isFinite(fraction))throw Error('缺少可复核的高亮区域或时间');
    let left=boxes.reduce((s,b)=>s+b.w,0)*Math.min(1,Math.max(0,fraction));
    c.save();
    try{
      c.fillStyle=color;
      if(style==='wash')c.globalCompositeOperation='multiply';
      for(const b of boxes){
        if(left<=0)break;
        const q=tx.rect(b),width=q.w*Math.min(left/b.w,1);
        if(style==='underline') c.fillRect(q.x,q.y+q.h*.94,width,Math.max(1,q.h*.07));
        else c.fillRect(q.x,q.y,width,q.h);
        left-=b.w;
      }
    }finally{c.restore()}
  }
  // Preload short sequences. Never use browser wall-clock video playback for offline renders.
  function sample(frames,seconds,fps){
    if(!frames.length||!(fps>0)||!Number.isFinite(seconds))throw Error('无效的序列帧时间');
    return frames[Math.max(0,Math.min(frames.length-1,Math.floor(seconds*fps+1e-7)))];
  }
  return {preload,read,placement,mark,sample};
})();
