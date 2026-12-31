import {$,clamp,clock,draw,timeline,preparePeaks,tuning,title} from './draw.js'
import {icon} from './icons.js'
import {transport} from './player.js'
import {editor} from './editor.js'

const form=$('config'), audio=$('player')
for(let i=0;i<=18;i++)form.elements.capo.add(new Option(i||'Нет',i))
function config(){
 const c=Object.fromEntries(new FormData(form))
 for(const k of ['sensitivity','minimum','threshold','smooth','frets','capo','low','high'])c[k]=Number(c[k])
 c.octaves=form.elements.octaves.checked
 c.chords=form.elements.chords.checked
 c.custom=c.custom.trim().split(/[ ,]+/).map(Number)
 if(c.custom.length!==6||!c.custom.every(m=>Number.isInteger(m)&&m>=0&&m<=103))throw Error('Введите 6 номеров MIDI от 0 до 103')
 return c
}
const s={duration:0,time:0,zoom:1,offset:0,cfg:config(),notes:[],selected:-1,range:null,loop:false}
const player=transport(s), edit=editor(s,player,arrange)
let file,track,job,url,busy=false,revision=0
function message(t,kind=''){
 $('status').className=kind;$('status').textContent=t;$('status').title=t
}
window.onunhandledrejection=e=>message(e.reason.message||String(e.reason),'error')
async function api(path,body,method='POST'){
 const headers={'X-TabForge':'1'}
 if(body&&!(body instanceof Blob)){headers['Content-Type']='application/json';body=JSON.stringify(body)}
 const r=await fetch('/api/'+path,{method,headers,body})
 if(!r.ok){
  const detail=await r.json().catch(()=>({}))
  throw Error(typeof detail.detail==='string'?detail.detail:'Проверьте параметры проекта или соединение с сервером')
 }
 return r
}
function refresh(){
 $('custom').hidden=s.cfg.tuning!=='custom'
 $('tune').textContent=tuning(s.cfg).map(v=>title(v+s.cfg.capo)).join('  ')
 const chords=s.notes.filter(n=>n.role==='root').length
 $('count').textContent='Нот · '+s.notes.length+(chords?'  /  Аккордов · '+chords:'')
 const out=s.notes.filter(n=>!n.string).length,low=s.notes.filter(n=>n.confidence<.6).length
 $('warning').textContent=[out?'Вне грифа · '+out:'',low?'Проверить · '+low:''].filter(Boolean).join('   ')
 $('export').disabled=!file
 draw(s)
}
async function arrange(notes){
 const current=++revision
 const result=await (await api('arrange',{notes,config:s.cfg})).json()
 if(current!==revision)return
 s.notes=result;refresh()
}
form.onsubmit=e=>e.preventDefault()
form.onchange=async e=>{
 $('custom').hidden=form.elements.tuning.value!=='custom'
 if(!form.reportValidity())return
 s.cfg=config()
 if(['mode','low','high','frets','capo','tuning','custom'].includes(e.target.name)){
  await arrange(s.notes)
  message('Аппликатура пересчитана. Лады указаны относительно каподастра.')
 }else if(file)message('Параметры применятся при следующем распознавании')
}
function zoom(value,offset){
 s.zoom=clamp(value,1,Math.max(1,s.duration/.35))
 const bar=$('scroll')
 bar.firstElementChild.style.width=(100*s.zoom)+'%'
 s.offset=clamp(offset??(s.time-.25*s.duration/s.zoom),0,s.duration*(1-1/s.zoom))
 bar.scrollLeft=s.duration?s.offset/s.duration*bar.firstElementChild.offsetWidth:0
 draw(s)
}
$('scroll').onscroll=e=>{
 if(!s.duration)return
 s.offset=e.target.scrollLeft/e.target.firstElementChild.offsetWidth*s.duration
 draw(s)
}
$('more').onclick=()=>zoom(s.zoom*1.6)
$('less').onclick=()=>zoom(s.zoom/1.6)
$('fit').onclick=()=>zoom(1)
$('wave').onwheel=e=>{e.preventDefault();zoom(s.zoom*(e.deltaY>0?.8:1.25))}
let anchor=null
$('wave').onpointerdown=e=>{
 if(!s.duration)return
 player.pause();anchor=timeline(s).t(e.offsetX);$('wave').setPointerCapture(e.pointerId)
}
$('wave').onpointermove=e=>{
 if(anchor===null)return
 const t=timeline(s).t(e.offsetX)
 if(Math.abs(anchor-t)>.06)s.range=[Math.min(t,anchor),Math.max(t,anchor)]
 draw(s)
}
$('wave').onpointerup=e=>{
 if(anchor===null)return
 const t=timeline(s).t(e.offsetX)
 if(Math.abs(t-anchor)<.06){
  if(s.range&&(t<s.range[0]||t>s.range[1]))s.range=null
  player.seek(t,false)
 }else{s.range=[Math.min(t,anchor),Math.max(t,anchor)];player.seek(s.range[0],false)}
 anchor=null
}
$('wave').onpointercancel=()=>anchor=null
$('clear').onclick=()=>{s.range=null;draw(s)}
const view=()=>({range:s.range,zoom:s.zoom,offset:s.offset,time:s.time,loop:s.loop,
 speed:$('speed').value,volume:$('volume').value,mix:$('mix').value,follow:$('follow').checked,show:$('show').checked})
async function load(f){
 if(!f||busy||job)return
 busy=true;player.pause();message('Декодирование записи…')
 try{
  let project=null
  if(/\.json$/i.test(f.name)){
   if(f.size>105*1024*1024)throw Error('Проект слишком большой')
   project=JSON.parse(await f.text())
   if(project.version!==1||!Array.isArray(project.notes)||!project.config||!project.view)throw Error('Неверный проект TabForge')
   const v=project.view
   if(![v.zoom,v.offset,v.time].every(Number.isFinite)||!['original','synth','both'].includes(v.mix)||
     ![...$('speed').options].some(o=>o.value===v.speed)||
     (v.range&&(!Array.isArray(v.range)||v.range.length!==2||!v.range.every(Number.isFinite)||v.range[0]<0||v.range[1]<=v.range[0])))
    throw Error('Некорректная шкала проекта')
   f=new File([Uint8Array.from(atob(project.audio),ch=>ch.charCodeAt(0))],project.filename)
  }
  if(f.size>64*1024*1024)throw Error('Лимит файла 64 МБ')
  const ext=f.name.split('.').pop().toLowerCase()
  const res=await api('load?ext='+encodeURIComponent(ext),f)
  const blob=await res.blob()
  const samples=await new OfflineAudioContext(1,1,22050).decodeAudioData(await blob.arrayBuffer())
  let restored=[]
  if(project){
   restored=await (await api('arrange',project)).json()
   if(restored.some(n=>n.end>samples.duration+.001)||project.view.range?.[1]>samples.duration+.001)throw Error('Ноты или выделение выходят за пределы записи')
   for(const [k,v] of Object.entries({chords:true,...project.config})){
    const el=form.elements.namedItem(k)
    if(!el)continue
    if(el.type==='checkbox')el.checked=v
    else el.value=Array.isArray(v)?v.join(' '):v
   }
   s.cfg=config()
  }
  track=res.headers.get('X-Track')
  if(url)URL.revokeObjectURL(url)
  // Prefer the original channels and sample rate when supported by the browser.
  const native=URL.createObjectURL(f)
  const probe=new Audio()
  probe.preload='metadata'
  const supported=await new Promise(resolve=>{
   probe.onloadedmetadata=()=>resolve(Math.abs(probe.duration-samples.duration)<.08)
   probe.onerror=()=>resolve(false)
   probe.src=native
   setTimeout(()=>resolve(false),2500)
  })
  if(!supported)URL.revokeObjectURL(native)
  audio.src=url=supported?native:URL.createObjectURL(blob)
  file=f;edit.reset();revision++
  const v=project?.view
  Object.assign(s,{duration:samples.duration,peaks:preparePeaks(samples.getChannelData(0)),time:0,
   notes:restored,selected:-1,range:v?.range||null,loop:!!v?.loop})
  $('loop').classList.toggle('on',s.loop)
  $('mix').value=v?.mix||'original';$('speed').value=v?.speed||'1×'
  $('volume').value=v?.volume??$('volume').value
  for(const id of ['show','follow'])$(id).checked=v?.[id]??$(id).checked
  $('drop').hidden=true
  $('filename').textContent=file.name
  $('total').textContent='/ '+clock(s.duration)
  $('format').textContent=ext.toUpperCase()+' · '+clock(s.duration)
  for(const id of ['run','play','add','save'])$(id).disabled=false
  player.sync();zoom(v?.zoom||1,v?.offset||0);player.seek(v?.time||0,false);refresh()
  message(project?'Проект восстановлен без повторного анализа':'Выделите фрагмент на волне или распознайте запись целиком')
 }finally{busy=false}
}
$('open').onclick=$('choose').onclick=()=>$('file').click()
$('file').onchange=e=>{load(e.target.files[0]);e.target.value=''}
$('demo').onclick=async()=>{
 const r=await fetch('practice.wav')
  if(!r.ok)throw Error('Запустите setup.bat для подготовки примера')
 await load(new File([await r.blob()],'Упражнение.wav'))
 if(file?.name==='Упражнение.wav')run()
}
window.ondragover=e=>{e.preventDefault();document.body.classList.add('drag')}
window.ondragleave=e=>{if(!e.relatedTarget)document.body.classList.remove('drag')}
window.ondrop=e=>{e.preventDefault();document.body.classList.remove('drag');load(e.dataTransfer.files[0])}
async function run(){
 if(job){
  await api('job/'+job,null,'DELETE');job=null;return
 }
 if(busy||!file||!form.reportValidity())return
 s.cfg=config()
 const [start,end]=s.range||[0,s.duration]
 busy=true;player.pause()
 const btn=$('run')
 $('progress').hidden=false;$('progress').value=0
 form.inert=true
 for(const id of ['add','open','tab','undo','redo'])$(id).inert=true
 try{
  message('Анализ на CPU. Первый запуск pYIN может занять несколько минут…')
  const id=job=await (await api('run?'+new URLSearchParams({track,start,end}),s.cfg)).json()
  while(job===id){
   const data=await (await api('job/'+id,null,'GET')).json()
   if(job!==id)break
   if(data.error)throw Error(data.error)
   $('progress').value=data.progress;btn.textContent='Отменить · '+data.progress+'%'
   if(data.notes){
    s.selected=-1
    await edit.commit([...s.notes.filter(n=>n.end<=start||n.start>=end),...data.notes])
    if(!s.playing&&data.notes.length){
     s.selected=s.notes.findIndex(n=>n.start>=start)
     const gaps=[]
     for(let i=1;i<s.notes.length;i++){
      const gap=s.notes[i].start-s.notes[i-1].start
      if(gap>.015&&s.notes[i].start>=start&&s.notes[i].start<end)gaps.push(gap)
     }
     gaps.sort((a,b)=>a-b)
     const spacing=gaps[Math.floor(gaps.length*.12)]||.4
     const target=s.duration*Math.max(70,34/spacing)/($('tab').clientWidth-60)
     if(target>s.zoom)zoom(target,start)
     draw(s)
    }
    const groups=data.notes.filter(n=>n.role==='root').length
    message(data.notes.length?'Распознано нот: '+data.notes.length+(groups?' · Аккордов: '+groups+' · В табулатуре показаны тоника и терция.':' · Нажмите на цифру, чтобы исправить ноту.'):'Нот не найдено. Проверьте фрагмент и порог уверенности.',data.notes.length?'':'warn')
    return
   }
   await new Promise(r=>setTimeout(r,350))
  }
  message('Анализ отменён')
 }finally{
  busy=false;job=null;form.inert=false
  for(const id of ['add','open','tab','undo','redo'])$(id).inert=false
  $('progress').hidden=true;btn.innerHTML=icon('spark')+'Распознать мелодию'
 }
}
$('run').onclick=run
$('settings').onclick=()=>$('prefs').showModal()
$('show').onchange=()=>draw(s)
$('export').onclick=()=>$('exports').showModal()
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close())
function download(blob,ext){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob)
 a.download=file.name.replace(/\.[^.]+$/,'')+'.'+ext;a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
async function save(ext){
 $('exports').close()
 if(ext==='json'){
  const reader=new FileReader()
  reader.onload=()=>download(new Blob([JSON.stringify({version:1,filename:file.name,config:s.cfg,notes:s.notes,view:view(),audio:reader.result.split(',')[1]})],{type:'application/json'}),'json')
  reader.readAsDataURL(file)
 }else{
  if(!s.notes.length)return message('Сначала распознайте или добавьте ноты','warn')
  download(await (await api('export/'+ext,{notes:s.notes,config:s.cfg})).blob(),ext)
 }
}
$('save').onclick=()=>save('json')
document.querySelectorAll('[data-ext]').forEach(b=>b.onclick=()=>save(b.dataset.ext))
new ResizeObserver(()=>draw(s)).observe($('wave'))
refresh()
