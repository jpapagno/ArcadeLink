import asyncio, json, struct, sys, time
from core import ROOT, RUNTIME

class Feed:
    def __init__(self, socket):
        self.socket = socket
        self.queue = asyncio.Queue(12)
        self.restart()

    def restart(self):
        self.wait_key = True
        while not self.queue.empty():
            self.queue.get_nowait()
        self.queue.put_nowait(b'r')

    def submit(self, kind, data):
        if self.queue.full():
            self.restart()
        if kind == b'v':
            key = b'\x00\x00\x00\x01\x67' in data
            if self.wait_key and not key:
                return
            self.wait_key = False
            if key:
                kind = b'k'
        self.queue.put_nowait(kind + data)

    async def send(self):
        while True:
            packet = await self.queue.get()
            await asyncio.wait_for(self.socket.send_bytes(packet), 2)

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
            for feed in self.peers.values():
                feed.restart()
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
                    for feed in self.peers.values():
                        feed.submit(kind,data)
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

    def set_speed(self, speed):
        self.pad('speed',speed)

    def pad(self,slot,state):
        if self.process and not self.process.stdin.is_closing():
            self.process.stdin.write(json.dumps([slot,state,time.perf_counter()]).encode()+b'\n')

    async def disconnect(self,slot):
        feed = self.peers.pop(slot,None)
        if feed:
            await feed.socket.close()
