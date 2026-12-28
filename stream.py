import asyncio, json, struct, sys, time
from fractions import Fraction
import av
import aioice.ice
from aiortc import MediaStreamTrack, RTCPeerConnection, RTCConfiguration, RTCSessionDescription, RTCRtpSender
from core import ROOT, RUNTIME

# Pin aioice's UDP sockets to loopback before creating any peer.
aioice.ice.get_host_addresses = lambda *args, **kwargs: ['127.0.0.1']

class Track(MediaStreamTrack):
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.queue = asyncio.Queue(6)
        self.wait_key = True
        self.offset = self.last = 0

    def restart(self):
        self.wait_key = True
        self.offset = self.last + (2 if self.kind == 'video' else 640)
        while not self.queue.empty():
            self.queue.get_nowait()

    def submit(self, pts, data):
        if self.queue.full():
            while not self.queue.empty():
                self.queue.get_nowait()
            self.wait_key = True
        if self.kind == 'video':
            if self.wait_key and b'\x00\x00\x00\x01\x67' not in data:
                return
            self.wait_key = False
            packet = av.Packet(data)
            packet.pts = pts
            packet.time_base = Fraction(1,60)
        else:
            packet = av.AudioFrame(format='s16',layout='stereo',samples=640)
            packet.sample_rate = 32000
            packet.planes[0].update(data)
            packet.pts = pts
            packet.time_base = Fraction(1,32000)
        packet.pts += self.offset
        self.last = packet.pts
        self.queue.put_nowait(packet)

    async def recv(self):
        return await self.queue.get()

class Stream:
    def __init__(self):
        self.process = None
        self.peers = {}
        self.stats = {}
        self.error = ''
        self.lock = asyncio.Lock()

    async def start(self,key,height,fps,bitrate):
        async with self.lock:
            if self.process:
                return
            self.error = ''
            self.stats = {}
            for _,tracks in self.peers.values():
                for track in tracks.values():
                    track.restart()
            with (RUNTIME/'worker.log').open('ab') as log:
                self.process = await asyncio.create_subprocess_exec(
                    sys.executable,str(ROOT/'worker.py'),key,str(height),str(fps),str(bitrate),
                    stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=log)
            self.task = asyncio.create_task(self.pump(self.process))

    async def pump(self,process):
        try:
            while True:
                header = await process.stdout.readexactly(13)
                kind,pts,length = struct.unpack('<cQI',header)
                data = await process.stdout.readexactly(length)
                if kind == b'm':
                    self.stats = json.loads(data)
                else:
                    for _,tracks in self.peers.values():
                        tracks[kind].submit(pts,data)
        except asyncio.IncompleteReadError:
            code = await process.wait()
            if code:
                self.error = f'Emulator exited ({code}). See runtime/worker.log'
        finally:
            self.process = None

    async def stop(self):
        async with self.lock:
            if self.process:
                self.process.stdin.close()
                await self.task

    def pad(self,slot,state):
        if self.process and not self.process.stdin.is_closing():
            self.process.stdin.write(json.dumps([slot,state,time.perf_counter()]).encode()+b'\n')

    async def disconnect(self,slot):
        peer = self.peers.pop(slot,None)
        if peer:
            await peer[0].close()

    async def offer(self,slot,sdp,receive):
        await self.disconnect(slot)
        pc = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        tracks = {b'v':Track('video'),b'a':Track('audio')}
        self.peers[slot] = pc,tracks
        @pc.on('datachannel')
        def channel(ch):
            if ch.label == 'pad':
                ch.on('message',lambda msg:receive(msg,ch))
            else:
                ch.close()
        # Never dial candidate addresses supplied by the browser.
        sdp = '\r\n'.join(line for line in sdp.splitlines() if not line.startswith('a=candidate:'))+'\r\n'
        if sdp.count('m=video ')!=1 or sdp.count('m=audio ')!=1 or sdp.count('m=application ')!=1:
            raise ValueError('Invalid media offer')
        await pc.setRemoteDescription(RTCSessionDescription(sdp,'offer'))
        for transceiver in pc.getTransceivers():
            kind = transceiver.kind
            track = tracks[b'v' if kind=='video' else b'a']
            transceiver.sender.replaceTrack(track)
            transceiver.direction = 'sendonly'
            codecs = RTCRtpSender.getCapabilities(kind).codecs
            transceiver.setCodecPreferences([codec for codec in codecs if codec.mimeType in ('video/H264','audio/opus')])
        await pc.setLocalDescription(await pc.createAnswer())
        return pc.localDescription.sdp
