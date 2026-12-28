import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'

import {playback} from './playback'
const local = location.origin==='http://127.0.0.1:8765'
const admin = local ? location.hash.slice(1) || sessionStorage.admin : ''
const invite = local ? '' : location.hash.slice(1)
if(admin) sessionStorage.admin = admin
history.replaceState(null,'','/')
const labels = ['C ↓','C ←','Z','Start','↑','↓','←','→','A','C ↑','L','R','C →','B','X','Y']
const defaults = ['KeyK','KeyJ','KeyZ','Enter','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','KeyX','KeyI','KeyQ','KeyE','KeyL','KeyC','KeyF','KeyV','KeyW','KeyS','KeyA','KeyD']
const buttons = [2,3,6,9,12,13,14,15,0,-1,4,5,-1,1,2,3]
let mapping:string[] = JSON.parse(localStorage.mapping || 'null') || defaults
if(mapping.length===18) mapping.splice(14,0,'KeyF','KeyV')
let held = new Set<string>(), taps = new Set<string>()
let ws:WebSocket, closePlayback:(()=>void)|undefined, timer:number
const times=new Map<number,number>()
let seq=0
const send=(op:string, data={})=>ws.send(JSON.stringify({op,...data}))
function connect(update:any,metric:any){
  ws=new WebSocket(location.origin.replace('http','ws')+'/lobby')
  ws.onopen=()=>{
    ws.send(JSON.stringify({admin}))
    if(sessionStorage.token) send('resume',{token:sessionStorage.token})
  }
  ws.onmessage=async e=>{
    const data=JSON.parse(e.data)
    if(data.clear) delete sessionStorage.token
    if(data.stats) (window as any).telemetry=data.stats
    if(data.token){
      data.error=""
      sessionStorage.token=data.token
      if(!window.VideoDecoder){
        update((old:any)=>({...old,error:'Use a current Chrome or Edge browser for playback'}))
        return
      }
      gc=data.room.key.startsWith('gc-')
      closePlayback=playback(data.ticket,(stats:any)=>metric((old:any)=>({...old,...stats})),()=>ws.close())
      poll()
    }
    if(data.ack && times.has(data.ack)){
      metric((old:any)=>({...old,rtt:(performance.now()-times.get(data.ack)!).toFixed(1)}))
      return
    }
    update((old:any)=>({...old,...data,offline:false}))
  }
  ws.onclose=()=>{
    closePlayback?.()
    closePlayback=undefined
    held.clear()
    taps.clear()
    clearInterval(timer)
    times.clear()
    update((old:any)=>({...old,offline:true,players:[],link:"",guestCode:"",running:false}))
    setTimeout(()=>connect(update,metric),1200)
  }
}
let gc=false
function poll(){
    timer=window.setInterval(()=>{
      const pad=navigator.getGamepads()?.find(Boolean)
      const down=(i:number)=>held.has(mapping[i])||taps.has(mapping[i])
      const keys=labels.flatMap((_,i)=>{
        if(!gc && i>=14)return []
        const axis=pad?.axes[i===1||i===12?2:3]||0
        const c=(i===0||i===12)?axis>.55:(i===1||i===9)&&axis<-.55
        const button=gc ? ([ -1,-1,5,9,12,13,14,15,0,-1,6,7,-1,1,2,3 ][i]) : buttons[i]
        return down(i)||pad?.buttons[button]?.pressed||c?[i]:[]
      })
      const xy=[0,1].map(i=>{
        const value=Number(down(i?17:19))-Number(down(i?16:18))||pad?.axes[i]||0
        return Math.round(Math.max(-1,Math.min(1,value))*32767)
      })
      taps.clear()
      if(ws.bufferedAmount<4096){
        if(++seq%10===0) times.set(seq,performance.now())
        times.delete(seq-100)
        send('pad',{state:JSON.stringify({seq,keys,xy,pad:!!pad})})
      }
    },1000/60)
  }
function CopyButton({value,label}:{value:string,label:string}){
  const [message,setMessage]=useState('')
  async function copy(){
    try{
      await navigator.clipboard.writeText(value)
      setMessage('Copied')
    }catch{
      setMessage('Select and copy manually')
    }
    window.setTimeout(()=>setMessage(''),2000)
  }
  return <button type="button" onClick={copy}>{message||label}</button>
}
function App(){
  const [state,set]=useState<any>({games:[],players:[]}),[net,metric]=useState<any>({})
  const [name,n]=useState(''),[code,c]=useState(''),[query,q]=useState('')
  const [keys,k]=useState(mapping),[editing,edit]=useState(-1)
  const [url,setUrl]=useState('')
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
    <header><strong><i>✦</i> Arcade Link</strong><span>{state.offline?'Reconnecting…':host?'Host console':local?'Local player':'Guest'}</span></header>
    {state.error&&<p role="alert">{state.error}</p>}
    {!me?<><h1>{local?'Game library':'Join game'}</h1>
      <section><input placeholder="Player name" value={name} onChange={e=>n(e.target.value)}/>
      {local&&<input placeholder="Room code" value={code} onChange={e=>c(e.target.value.toUpperCase())}/>}
      {!local&&!invite&&<input placeholder="Guest code" autoComplete="off" value={code} onChange={e=>c(e.target.value.toUpperCase())}/>}
      <button onClick={()=>send('join',{name,code,invite:invite||code.replace(/[\s-]/g,'')})}>Join room</button></section>
      {local&&<input placeholder="Search games or consoles" onChange={e=>q(e.target.value.toLowerCase())}/>}
      {local&&games.filter((g:any)=>(g.title+' '+g.console).toLowerCase().includes(query)).map((g:any)=>
        <article key={g.key}><div className="art">✦</div><div><h2>{g.title}</h2><span>{g.console} · {g.available?'Core ready':'Core missing'}</span></div>
        {host&&<button disabled={!g.available} onClick={()=>send('create',{name,key:g.key})}>Create room</button>}</article>)}</>:
      <><h1>{game?.title}</h1><section><strong>{local?<>Room <code>{room.code}</code></>:'Private room'}</strong>
        {host&&<CopyButton label="Copy guest code" value={room.code}/>}<button onClick={leave}>{host?'Close room':'Leave'}</button></section>
      {state.guests&&<details><summary>Guest invitations</summary>
        <p>Share the guest address and room code with everyone. Removing guests changes the code.</p>
        <section><input placeholder="https://….trycloudflare.com" value={room.url||url} readOnly={!!room.url} onChange={e=>setUrl(e.target.value)}/>
        {!room.url&&<button onClick={()=>send('invite',{url,registerOnly:true})}>Use address</button>}
        {room.url&&<CopyButton label="Copy guest address" value={room.url}/>}
        <button onClick={()=>send('invite',{url:room.url||url})}>Create one-use link</button>
        <button onClick={()=>send('revoke')}>Remove guests</button></section>
        {state.link&&<section>
          <label>One-use link <input aria-label="Guest invitation" readOnly value={state.link} onClick={e=>e.currentTarget.select()}/></label>
          <CopyButton label="Copy one-use link" value={state.link}/>
        </section>}
      </details>}
      <div className="grid">{[0,1,2,3].map(i=>{
        const p=players.find((v:any)=>v.slot===i)
        return <aside key={i}><b>P{i+1}</b> {p?.name||'Open'}<small>{p?p.online?(p.pad?'Gamepad':'Keyboard')+(p.ready?' · Ready':' · Waiting'):'Disconnected':'Available'}</small></aside>
      })}</div>
      <section><button onClick={()=>send('ready')}>{me.ready?'Unready':'Ready'}</button>
      {host&&(running?<button onClick={()=>send('stop')}>Stop</button>:<>
        {[[height,h,[480,720,1080],'p'],[fps,f,[30,60],' FPS'],[mbps,b,[2,5,8],' Mbps']].map(([v,set,opts,unit]:any)=>
          <select key={unit} value={v} onChange={e=>set(+e.target.value)}>{opts.map((o:number)=><option key={o} value={o}>{o}{unit}</option>)}</select>)}
        <button disabled={!players.every((p:any)=>p.ready)} onClick={()=>send('start',{height,fps,mbps})}>Launch</button></>)}</section>
      {running&&host&&<section>
        <strong>Game speed</strong>
        {[.5,1,1.5,2,3,4].map(speed=><button key={speed} aria-pressed={(stats.speed??1)===speed}
          onClick={()=>send('speed',{speed})}>{speed}×</button>)}
      </section>}
      {running&&<><canvas/>
        <button onClick={()=>document.querySelector('canvas')?.requestFullscreen()}>Fullscreen</button></>}
      <details open><summary>Performance</summary>
        <div className="grid">{Object.entries({'Game speed':(stats.speed??1)+'×','Core Hz':stats.core,'Stream FPS':stats.fps,'Encoder':stats.encoder,'Encode ms':stats.encode,'Capture ms':stats.capture,'Input ms':stats.input,'CPU %':system.cpu,'GPU %':system.gpu,'NVENC %':system.nvenc,'RTT ms':net.rtt,'Mbps':net.rate,'Dropped frames':net.drops,'Browser FPS':net.fps}).map(([label,v])=><aside key={label}>{label}<small>{String(v??'—')}</small></aside>)}</div>
      </details>
      <details><summary>Keyboard mapping</summary>{[...labels,'Stick ↑','Stick ↓','Stick ←','Stick →'].map((label,i)=>!gc&&i>=14&&i<16?null:<button key={label} onClick={()=>edit(i)}>{label} · {editing===i?'Press key':keys[i]}</button>)}</details></>}
  </main>
}
createRoot(document.getElementById('root')!).render(<App/>)
