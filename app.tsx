import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'

const admin = location.hash.slice(1) || sessionStorage.admin
if(admin) sessionStorage.admin = admin
history.replaceState(null,'','/')
const labels = ['C ↓','C ←','Z','Start','↑','↓','←','→','A','C ↑','L','R','C →','B']
const defaults = ['KeyK','KeyJ','KeyZ','Enter','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','KeyX','KeyI','KeyQ','KeyE','KeyL','KeyC','KeyW','KeyS','KeyA','KeyD']
const buttons = [2,3,6,9,12,13,14,15,0,-1,4,5,-1,1]
let mapping:string[] = JSON.parse(localStorage.mapping || 'null') || defaults
let held = new Set<string>(), taps = new Set<string>()
let ws:WebSocket, pc:RTCPeerConnection, timer:number, statsTimer:number
let media = new MediaStream()
let seq=0
const send=(op:string, data={})=>ws.send(JSON.stringify({op,...data}))
function connect(update:any,metric:any){
  ws=new WebSocket('ws://127.0.0.1:8765/lobby')
  ws.onopen=()=>{
    ws.send(JSON.stringify({admin}))
    if(sessionStorage.token) send('resume',{token:sessionStorage.token})
  }
  ws.onmessage=async e=>{
    const data=JSON.parse(e.data)
    if(data.clear) delete sessionStorage.token
    if(data.stats) (window as any).telemetry=data.stats
    if(data.token){
      sessionStorage.token=data.token
      offer(metric)
    }
    if(data.answer) await pc.setRemoteDescription({type:'answer',sdp:data.answer})
    update((old:any)=>({...old,...data,offline:false}))
  }
  ws.onclose=()=>{
    pc?.close()
    held.clear()
    taps.clear()
    clearInterval(timer)
    clearInterval(statsTimer)
    update((old:any)=>({...old,offline:true,players:[]}))
    setTimeout(()=>connect(update,metric),1200)
  }
}
async function offer(metric:any){
  pc=new RTCPeerConnection({iceServers:[]})
  ;(window as any).connection=pc
  media=new MediaStream()
  pc.ontrack=e=>media.addTrack(e.track)
  for(const kind of ['video','audio']){
    const t=pc.addTransceiver(kind,{direction:'recvonly'})
    if(kind==='video') t.setCodecPreferences(RTCRtpReceiver.getCapabilities(kind)!.codecs.filter(c=>c.mimeType==='video/H264'))
  }
  const channel=pc.createDataChannel('pad',{ordered:false,maxRetransmits:0})
  const times=new Map<number,number>()
  let rtt=0
  channel.onmessage=e=>{rtt=performance.now()-(times.get(+e.data)||performance.now())}
  channel.onopen=()=>{
    timer=window.setInterval(()=>{
      const pad=navigator.getGamepads()?.find(Boolean)
      const down=(i:number)=>held.has(mapping[i])||taps.has(mapping[i])
      const keys=labels.flatMap((_,i)=>{
        const axis=pad?.axes[i===1||i===12?2:3]||0
        const c=(i===0||i===12)?axis>.55:(i===1||i===9)&&axis<-.55
        return down(i)||pad?.buttons[buttons[i]]?.pressed||c?[i]:[]
      })
      const xy=[0,1].map(i=>{
        const value=Number(down(i?15:17))-Number(down(i?14:16))||pad?.axes[i]||0
        return Math.round(Math.max(-1,Math.min(1,value))*32767)
      })
      taps.clear()
      if(channel.bufferedAmount<4096){
        if(++seq%10===0) times.set(seq,performance.now())
        times.delete(seq-100)
        channel.send(JSON.stringify({seq,keys,xy,pad:!!pad}))
      }
    },1000/60)
  }
  let bytes=0, last=performance.now()
  statsTimer=window.setInterval(async()=>{
    const all=await pc.getStats()
    all.forEach(s=>{
      if(s.type==='inbound-rtp'&&s.kind==='video'){
        const now=performance.now()
        metric({rtt:rtt.toFixed(1),fps:s.framesPerSecond,loss:s.packetsLost,
          rate:((s.bytesReceived-bytes)*.008/(now-last)).toFixed(2),
          decode:(1000*s.totalDecodeTime/s.framesDecoded).toFixed(1),
          jitter:(1000*s.jitterBufferDelay/s.jitterBufferEmittedCount).toFixed(1)})
        bytes=s.bytesReceived
        last=now
      }
    })
  },1000)
  await pc.setLocalDescription(await pc.createOffer())
  send('offer',{sdp:pc.localDescription!.sdp})
}
function App(){
  const [state,set]=useState<any>({games:[],players:[]}),[net,metric]=useState<any>({})
  const [name,n]=useState(''),[code,c]=useState(''),[query,q]=useState('')
  const [keys,k]=useState(mapping),[editing,edit]=useState(-1)
  const [height,h]=useState(720),[fps,f]=useState(60),[mbps,b]=useState(5)
  useEffect(()=>connect(set,metric),[])
  useEffect(()=>{
    window.onkeydown=e=>{
      if(e.target instanceof HTMLInputElement)return
      if(editing>=0){
        mapping=keys.map((v,i)=>i===editing?e.code:v)
        localStorage.mapping=JSON.stringify(mapping)
        k(mapping)
        edit(-1)
        return
      }
      if(mapping.includes(e.code)&&state.running){
        e.preventDefault()
        held.add(e.code)
        if(!e.repeat)taps.add(e.code)
      }
    }
    window.onkeyup=e=>held.delete(e.code)
    window.onblur=()=>{held.clear();taps.clear()}
  },[editing,keys,state.running])
  const {games,host,room,players,slot,running,stats={},system={}}=state
  const me=players.find((p:any)=>p.slot===slot)
  const game=games.find((g:any)=>g.key===room?.key)
  const leave=()=>{delete sessionStorage.token;send('leave')}
  return <main>
    <header><strong><i>✦</i> Arcade Link</strong><span>{state.offline?'Reconnecting…':host?'Host console':'Local player'} · 127.0.0.1</span></header>
    {state.error&&<p role="alert">{state.error}</p>}
    {!me?<><h1>Game library</h1>
      <section><input placeholder="Player name" value={name} onChange={e=>n(e.target.value)}/>
      <input placeholder="Room code" value={code} onChange={e=>c(e.target.value.toUpperCase())}/>
      <button onClick={()=>send('join',{name,code})}>Join room</button></section>
      <input placeholder="Search games or consoles" onChange={e=>q(e.target.value.toLowerCase())}/>
      {games.filter((g:any)=>(g.title+' '+g.console).toLowerCase().includes(query)).map((g:any)=>
        <article key={g.key}><div className="art">✦</div><div><h2>{g.title}</h2><span>{g.console} · {g.available?'Core ready':'Core missing'}</span></div>
        {host&&<button disabled={!g.available} onClick={()=>send('create',{name,key:g.key})}>Create room</button>}</article>)}</>:
      <><h1>{game?.title}</h1><section><strong>Room <code>{room.code}</code></strong><button onClick={leave}>{host?'Close room':'Leave'}</button></section>
      <div className="grid">{[0,1,2,3].map(i=>{
        const p=players.find((v:any)=>v.slot===i)
        return <aside key={i}><b>P{i+1}</b> {p?.name||'Open'}<small>{p?p.online?(p.pad?'Gamepad':'Keyboard')+(p.ready?' · Ready':' · Waiting'):'Disconnected':'Available'}</small></aside>
      })}</div>
      <section><button onClick={()=>send('ready')}>{me.ready?'Unready':'Ready'}</button>
      {host&&(running?<button onClick={()=>send('stop')}>Stop</button>:<>
        {[[height,h,[480,720,1080],'p'],[fps,f,[30,60],' FPS'],[mbps,b,[2,5,8],' Mbps']].map(([v,set,opts,unit]:any)=>
          <select key={unit} value={v} onChange={e=>set(+e.target.value)}>{opts.map((o:number)=><option key={o} value={o}>{o}{unit}</option>)}</select>)}
        <button disabled={!players.every((p:any)=>p.ready)} onClick={()=>send('start',{height,fps,mbps})}>Launch</button></>)}</section>
      {running&&<><video autoPlay playsInline controls ref={v=>{if(v&&v.srcObject!==media)v.srcObject=media}}/>
        <button onClick={()=>document.querySelector('video')?.requestFullscreen()}>Fullscreen</button></>}
      <details open><summary>Performance</summary>
        <div className="grid">{Object.entries({'Core Hz':stats.core,'Stream FPS':stats.fps,'Encoder':stats.encoder,'Encode ms':stats.encode,'Capture ms':stats.capture,'Input ms':stats.input,'CPU %':system.cpu,'GPU %':system.gpu,'NVENC %':system.nvenc,'RTT ms':net.rtt,'Mbps':net.rate,'Lost packets':net.loss,'Decode ms':net.decode,'Jitter ms':net.jitter,'Browser FPS':net.fps}).map(([label,v])=><aside key={label}>{label}<small>{String(v??'—')}</small></aside>)}</div>
      </details>
      <details><summary>Keyboard mapping</summary>{[...labels,'Stick ↑','Stick ↓','Stick ←','Stick →'].map((label,i)=><button key={label} onClick={()=>edit(i)}>{label} · {editing===i?'Press key':keys[i]}</button>)}</details></>}
  </main>
}
createRoot(document.getElementById('root')!).render(<App/>)
