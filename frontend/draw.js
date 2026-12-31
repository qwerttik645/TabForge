export const $=id=>document.getElementById(id)
export const clamp=(v,l,h)=>Math.max(l,Math.min(v,h))
export const clock=t=>String(Math.floor(t/60)).padStart(2,'0')+':'+(Math.floor(t*100)%6000/100).toFixed(2).padStart(5,'0')
export const title=m=>'C C# D D# E F F# G G# A A# B'.split(' ')[m%12]+(Math.floor(m/12)-1)
export const tuning=cfg=>({E:[64,59,55,50,45,40],Eb:[63,58,54,49,44,39],D:[62,57,53,48,43,38],'Drop D':[64,59,55,50,45,38],'Drop C':[62,57,53,48,43,36]})[cfg.tuning]||cfg.custom
const lime='#a8e063',gray='#9298a2',white='#f1f1f1',orange='#f2b84b'
function pen(id){
 const el=$(id), w=el.clientWidth,h=el.clientHeight,r=devicePixelRatio
 if(el.width!==Math.round(w*r)||el.height!==Math.round(h*r)){
  el.width=Math.round(w*r);el.height=Math.round(h*r)
 }
 const c=el.getContext('2d')
 c.setTransform(r,0,0,r,0,0);c.clearRect(0,0,w,h)
 function rect(x,y,a,b,color){c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),a,b)}
 function text(t,x,y,color=gray,size=12){
  c.fillStyle=color;c.font=size+'px Consolas, monospace';c.textAlign='center';c.textBaseline='middle';c.fillText(t,x,y)
 }
 function dot(x,y,r,fill,border=fill){
  c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=fill;c.fill();c.strokeStyle=border;c.stroke()
 }
 return {w,h,c,rect,text,dot}
}
export function preparePeaks(data){
 const peaks=new Float32Array(Math.ceil(data.length/32))
 for(let i=0;i<data.length;i++)peaks[i>>5]=Math.max(peaks[i>>5],Math.abs(data[i]))
 return peaks
}
export function timeline(s){
 const w=$('wave').clientWidth-60, span=(s.duration||10)/s.zoom
 const px=w/span, left=s.offset
 return {px,span,left,x:t=>42+(t-left)*px,t:x=>clamp((x-42)/px+left,0,s.duration)}
}
function drawNeck(s,n,strings){
 const {w,h,rect,text,dot}=pen('neck')
 const frets=s.cfg.frets-s.cfg.capo,dx=(w-60)/(frets+.5),dy=(h-46)/5
 const pos=f=>f?48+(f-.5)*dx:29
 const y=i=>14+dy*i
 rect(47,7,w-59,h-32,'#202328')
 for(let f=0;f<=frets;f++){
  const physical=f+s.cfg.capo
  rect(46+dx*f,7,f?1:3,h-32,f?'#555961':'#aaaeb5')
  text(f,pos(f),h-11,f%12===0?white:gray,11)
  if(f&&[3,5,7,9].includes(physical%12))dot(pos(f),y(2.5),3,'#4e535a')
  if(f&&physical%12===0)for(let k of [1.5,3.5])dot(pos(f),y(k),3,'#4e535a')
 }
 strings.forEach((v,i)=>{
  rect(46,y(i),w-57,1+i*.19,'#777c84')
  text(title(v).slice(0,-1),10,y(i),gray,11)
 })
 if(n)for(let [st,f] of n.positions){
  const current=n.string===st
  if(!current&&!$('show').checked)continue
  dot(pos(f),y(st-1),Math.min(11,dx*.46),current?lime:'#283425',lime)
  text(f,pos(f),y(st-1),current?'#101113':lime,12)
 }
 $('info').innerHTML=n?'<b>'+n.note+'</b><span>'+n.frequency+' Гц</span><span>'+(n.string?'Струна '+n.string+' · лад '+n.fret:'Вне диапазона')+'</span><span>Длина '+n.duration.toFixed(3)+' с</span><span>Уверенность '+Math.round(n.confidence*100)+'%</span>'+(n.locked?'Закреплено':''):'Выберите ноту на табулатуре'
}
export function draw(s){
 const {left,span,px,x}=timeline(s),right=left+span
 let current=s.notes.findIndex(n=>n.start<=s.time&&n.end>s.time)
 if(!s.playing&&s.selected>=0)current=s.selected
 const strings=tuning(s.cfg).map(v=>v+s.cfg.capo)
 const a=pen('wave'),b=pen('tab'),center=a.h*.52
 const tick=[.01,.02,.05,.1,.2,.5,1,2,5,10,15,30,60,120].find(d=>d*px>74)||120
 for(let j=Math.ceil(left/tick);s.duration&&j*tick<=right;j++){
  const xx=x(j*tick)
  for(const p of [a,b])p.rect(xx,0,1,p.h,'#ffffff0d')
  if(xx<a.w-25)a.text(clock(j*tick).slice(0,tick>=1?5:8),xx,11,gray,11)
 }
 if(s.peaks){
  const k=22050/32/px
  for(let i=0;i<a.w-60;i+=2){
   let peak=0
   for(let j=Math.floor((left*px+i)*k);j<Math.ceil((left*px+i+2)*k);j++)peak=Math.max(peak,s.peaks[j]||0)
   let h=Math.max(1,Math.sqrt(peak)*(a.h-50)*.5)
   a.rect(i+42,center-h,1.5,h*2,i+42<x(s.time)?lime:'#93a799')
  }
 }
 const y=st=>21+(st-1)*(b.h-42)/5
 strings.forEach((m,i)=>{
  b.text(title(m),19,y(i+1),gray,12)
  b.rect(38,y(i+1),b.w-51,1,'#51555d')
 })
 for(let p of [a,b]){
  p.c.save();p.c.beginPath();p.c.rect(32,0,p.w-36,p.h);p.c.clip()
  if(s.range){
   let [l,r]=s.range.map(x)
   p.rect(l,0,r-l,p.h,'#a8e06318')
   for(let v of [l,r])p.rect(v,0,1,p.h,'#a8e06388')
  }
  if(s.duration)p.rect(x(s.time),0,1,p.h,lime)
 }
 s.hits=[]
 s.notes.forEach((n,i)=>{
  if(n.end<left||n.start>right)return
  const xx=x(n.start),yy=y(n.string||3),width=Math.max(2,n.duration*px-2)
  const color=!n.string?'#e96b6b':n.confidence<.6?orange:white,active=i===current
  a.rect(xx,a.h-8-((n.midi-32)/60)*13,width,4,active?lime:color===white?'#899f75':color)
  b.rect(xx,yy-1,width,3,active?lime:'#78876a')
  b.rect(xx-10,yy-10,21,21,active?lime:'#191b1f')
  b.text(n.string?n.fret:'!',xx,yy+1,active?'#101113':color,16)
  if(n.locked)b.rect(xx-6,yy+10,12,2,lime)
  s.hits.push({xx,yy,i})
 })
 a.c.restore();b.c.restore()
 drawNeck(s,s.notes[current],strings)
 $('time').textContent=clock(s.time)
 $('zoom').textContent=Math.round(100*s.zoom)+'%'
 $('clear').hidden=!s.range
 if(s.range)$('clear').textContent=(s.range[1]-s.range[0]).toFixed(2)+' с ×'
}
