import {$,title,tuning,draw,clamp} from './draw.js'
import {tone} from './player.js'
export function editor(s,player,arrange){
 let past=[],future=[],index
 function buttons(){
  $('undo').disabled=!past.length
  $('redo').disabled=!future.length
 }
 function reset(){past=[];future=[];buttons()}
 async function commit(notes){
  const before=s.notes
  await arrange(notes)
  past.push(before);if(past.length>80)past.shift()
  future=[];buttons()
 }
 function travel(from,to){
  if(!from.length)return
  const before=s.notes
  player.pause();s.selected=-1
  arrange(from.at(-1)).then(()=>{to.push(before);from.pop();buttons()})
 }
 $('undo').onclick=()=>travel(past,future)
 $('redo').onclick=()=>travel(future,past)
 const base=st=>tuning(s.cfg)[st-1]+s.cfg.capo
 function choices(prefer){
  const midi=+$('pitch').value
  $('name').textContent=title(midi)
  const opts=$('options')
  opts.replaceChildren()
  for(let st=1;st<=6;st++){
   const f=midi-base(st)
   if(f>=0&&f<=s.cfg.frets-s.cfg.capo)opts.add(new Option('Струна '+st+' · лад '+f,st))
  }
  if([...opts.options].some(o=>+o.value===prefer))opts.value=prefer
  $('string').value=opts.value
  $('fret').value=opts.value?midi-base(+opts.value):''
  $('lock').disabled=!opts.value
  if(!opts.value){opts.add(new Option('Вне диапазона',''));$('lock').checked=false}
 }
 function show(i){
  if(!s.duration)return
  player.pause();index=i
  const n=s.notes[i]||{start:Math.min(s.duration-.05,s.time),midi:57,duration:.25}
  player.seek(n.start);s.selected=i;draw(s)
  $('start').value=n.start
  $('length').value=Math.min(n.duration,s.duration-n.start).toFixed(5)
  $('pitch').value=n.midi
  $('fret').max=s.cfg.frets-s.cfg.capo
  $('lock').checked=!!n.locked
  choices(n.string)
  $('remove').hidden=i<0
  $('edit').showModal()
 }
 $('pitch').oninput=()=>choices(+$('string').value)
 $('options').onchange=()=>{choices(+$('options').value);$('lock').checked=true}
 for(const id of ['string','fret'])$(id).onchange=()=>{
  const st=+$('string').value
  if(st>=1&&st<=6&&$('fret').validity.valid){
   $('pitch').value=base(st)+Number($('fret').value)
   choices(st);$('lock').checked=true
  }
 }
 $('preview').onclick=()=>tone(+$('pitch').value,clamp(+$('length').value,.08,4))
 $('noteForm').onsubmit=async e=>{
  e.preventDefault()
  const start=+$('start').value,end=start+Number($('length').value)
  if(end>s.duration+.00001)return alert('Нота выходит за конец записи')
  const note={start,end:Math.min(s.duration,end),midi:+$('pitch').value,confidence:1,
   string:+$('string').value,fret:+$('fret').value,locked:$('lock').checked}
  const notes=s.notes.slice()
  if(index<0)notes.push(note);else notes[index]=note
  await commit(notes)
  $('edit').close();player.seek(start)
  s.selected=s.notes.findIndex(n=>n.start===start&&n.midi===note.midi);draw(s)
 }
 function remove(i){
  if(i<0)return
  s.selected=-1;commit(s.notes.filter((_,k)=>k!==i))
 }
 $('remove').onclick=()=>{remove(index);$('edit').close()}
 $('add').onclick=()=>show(-1)
 function hit(e){
  return s.hits.filter(h=>Math.abs(h.xx-e.offsetX)<(h.label?16:12)&&Math.abs(h.yy-e.offsetY)<11)
   .sort((a,b)=>Math.hypot(a.xx-e.offsetX,a.yy-e.offsetY)-Math.hypot(b.xx-e.offsetX,b.yy-e.offsetY))[0]
 }
 $('tab').onmousemove=e=>$('tab').style.cursor=hit(e)?'pointer':'default'
 $('tab').onclick=e=>{
  const h=hit(e)
  if(h?.label){
   player.seek(s.notes[h.i].start)
   s.selected=h.i;draw(s)
  }else if(h)show(h.i)
 }
 window.addEventListener('keydown',e=>{
  if(document.querySelector('dialog[open]')||$('tab').inert||e.target.matches('input,select,summary')||!s.duration)return
  let i=s.selected
  if(e.code==='Space'){e.preventDefault();player.toggle();return}
  if(e.ctrlKey&&['KeyZ','KeyY'].includes(e.code)){
   e.preventDefault();$(e.code==='KeyZ'?'undo':'redo').click();return
  }
  if(e.key==='Delete')remove(i)
  if(!e.key.startsWith('Arrow')||!s.notes.length)return
  e.preventDefault();player.pause()
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
   const d=e.key==='ArrowRight'?1:-1
   if(i<0)i=d>0?s.notes.findIndex(n=>n.start>=s.time):s.notes.findLastIndex(n=>n.start<s.time)
   else i+=d
   i=clamp(i,0,s.notes.length-1)
   player.seek(s.notes[i].start);s.selected=i;draw(s)
  }else if(i>=0){
   const notes=s.notes.slice()
   notes[i]={...notes[i],midi:clamp(notes[i].midi+(e.key==='ArrowUp'?1:-1),0,127),locked:false,confidence:1}
   commit(notes)
  }
 })
 return {reset,commit}
}
