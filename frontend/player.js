import {$,draw,timeline,clamp} from './draw.js'
import {icon} from './icons.js'
const audio=$('player')
let context,master,frame,next=0,score
const voices=new Set()
function init(){
 if(!context){
  context=new AudioContext()
  master=context.createGain()
  master.connect(context.destination)
 }
 context.resume()
 master.gain.value=+$('volume').value
}
function silence(){
 for(const voice of voices)voice.stop()
 voices.clear()
 score=null
}
function schedule(m,t,duration,level){
 const g=context.createGain(),voice=context.createOscillator()
 voices.add(voice)
 voice.onended=()=>{voices.delete(voice);voice.disconnect();g.disconnect()}
 voice.type='triangle';voice.frequency.value=440*2**((m-69)/12)
 g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(level,t+Math.min(.006,duration*.5))
 g.gain.exponentialRampToValueAtTime(level*.28,t+duration)
 g.gain.linearRampToValueAtTime(0,t+duration+.01)
 voice.connect(g).connect(master);voice.start(t);voice.stop(t+duration+.02)
}
export function tone(m,duration){
 init();silence()
 schedule(m,context.currentTime,duration,.32)
}
function playAhead(s,limit){
 if(score!==s.notes){
  silence()
  score=s.notes
  next=0
 }
 const now=context.currentTime,rate=audio.playbackRate
 while(next<score.length&&score[next].start<Math.min(limit,s.time+.14*rate)){
  const n=score[next++],start=Math.max(s.time,n.start),end=Math.min(limit,n.end)
  if(end>start)schedule(n.midi,now+(start-s.time)/rate,(end-start)/rate,n.chord ? .21 : .32)
 }
}
export function transport(s){
 function sync(){
  audio.muted=$('mix').value==='synth'
  audio.volume=+$('volume').value
  audio.preservesPitch=true
  audio.playbackRate=parseFloat($('speed').value)
  if(master)master.gain.value=audio.volume
  silence()
 }
 function scrollToTime(){
  const {span}=timeline(s)
  if(s.time<s.offset||s.time>s.offset+.97*span){
   s.offset=clamp(s.time-.1*span,0,s.duration-span)
   $('scroll').scrollLeft=s.offset/s.duration*$('scroll').firstElementChild.offsetWidth
  }
 }
 function seek(t,follow=true){
  if(!s.duration)return
  silence();s.time=audio.currentTime=clamp(t,0,s.duration)
  s.selected=-1
  if(follow)scrollToTime()
  draw(s)
 }
 function pause(){
  cancelAnimationFrame(frame);audio.pause();silence();s.playing=false
  $('play').innerHTML=icon('play');draw(s)
 }
 function tick(){
  if(!s.playing)return
  s.time=audio.currentTime
  const [l,r]=s.range||[0,s.duration]
  if(s.time>=r||audio.ended){
   if(s.loop){seek(l);if(audio.paused)audio.play().catch(pause)}
   else{pause();seek(r);return}
  }
  if($('mix').value!=='original')playAhead(s,r)
  if($('follow').checked)scrollToTime()
  draw(s);frame=requestAnimationFrame(tick)
 }
 async function toggle(){
  if(!s.duration)return
  if(s.playing)return pause()
  const [l,r]=s.range||[0,s.duration]
  if(s.time<l||s.time>=r-.001)seek(l)
  init();sync();s.selected=-1
  s.playing=true;$('play').innerHTML=icon('pause')
  try{await audio.play();tick()}catch(e){pause();$('status').textContent='Не удалось начать воспроизведение'}
 }
 $('play').onclick=toggle
 $('stop').onclick=()=>{pause();seek(s.range?.[0]||0)}
 $('home').onclick=()=>seek(s.range?.[0]||0)
 $('loop').onclick=()=>{$('loop').classList.toggle('on',s.loop=!s.loop)}
 $('volume').oninput=()=>{audio.volume=+$('volume').value;if(master)master.gain.value=audio.volume}
 for(const id of ['speed','mix'])$(id).oninput=sync
 return {pause,seek,toggle,sync}
}
