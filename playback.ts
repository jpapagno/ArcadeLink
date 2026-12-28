// One downstream socket. The lobby socket carries controller snapshots independently.
export function playback(ticket:string, metric:(data:any)=>void, disconnect:()=>void){
  const socket = new WebSocket(location.origin.replace('http','ws')+'/media')
  socket.binaryType = 'arraybuffer'
  socket.onopen = ()=>socket.send(ticket)
  const audio = new AudioContext({latencyHint:'interactive'})
  const active = new Set<AudioBufferSourceNode>()
  let next = 0, frames = 0, bytes = 0, drops = 0, last = performance.now()
  let waiting = true, timestamp = 0, energy = 0
  const telemetry = {frames:0,energy:0,drops:0}
  Object.assign(window,{playbackStats:telemetry})
  const decoder = new VideoDecoder({
    output(frame){
      const canvas = document.querySelector('canvas')
      if(canvas){
        if(canvas.width!==frame.displayWidth || canvas.height!==frame.displayHeight){
          canvas.width=frame.displayWidth
          canvas.height=frame.displayHeight
        }
        canvas.getContext('2d')!.drawImage(frame,0,0)
        frames++
        telemetry.frames++
      }
      frame.close()
    },
    error:disconnect
  })
  function reset(){
    for(const source of active) source.stop()
    active.clear()
    next=0
    waiting=true
    decoder.reset()
    decoder.configure({codec:'avc1.42c020',optimizeForLatency:true})
  }
  function sound(data:ArrayBuffer){
    if(audio.state!=='running')return
    const pcm = new Int16Array(data.slice(1))
    const frame = audio.createBuffer(2,pcm.length/2,32000)
    for(let channel=0;channel<2;channel++){
      const samples = frame.getChannelData(channel)
      for(let i=0;i<samples.length;i++){
        samples[i]=pcm[i*2+channel]/32768
        energy+=samples[i]*samples[i]
      }
    }
    telemetry.energy=energy
    const source=audio.createBufferSource()
    source.buffer=frame
    source.connect(audio.destination)
    if(next<audio.currentTime || next>audio.currentTime+.12) next=audio.currentTime+.025
    source.start(next)
    next+=frame.duration
    active.add(source)
    source.onended=()=>active.delete(source)
  }
  socket.onmessage=event=>{
    if(decoder.state==='closed')return
    const packet = new Uint8Array(event.data)
    bytes+=packet.length
    const kind = String.fromCharCode(packet[0])
    if(kind==='r')return reset()
    if(kind==='a')return sound(event.data)
    if(decoder.decodeQueueSize>5)reset()
    if(kind==='k')waiting=false
    if(waiting){
      telemetry.drops=++drops
      return
    }
    decoder.decode(new EncodedVideoChunk({type:kind==='k'?'key':'delta',timestamp:timestamp++,data:packet.subarray(1)}))
  }
  const timer=window.setInterval(()=>{
    const now=performance.now()
    metric({fps:Math.round(frames*1000/(now-last)),rate:(bytes*.008/(now-last)).toFixed(2),drops})
    frames=bytes=0
    last=now
  },1000)
  const resume=()=>audio.resume()
  window.addEventListener('pointerdown',resume)
  socket.onclose=disconnect
  return ()=>{
    window.removeEventListener('pointerdown',resume)
    clearInterval(timer)
    socket.onclose=null
    socket.close()
    if(decoder.state!=='closed')decoder.close()
    audio.close()
  }
}
