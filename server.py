import asyncio, json, secrets, time, subprocess, sys, webbrowser, os
import psutil, uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from stream import Stream
from core import ROOT, DLL, library

app = FastAPI()
origin = 'http://127.0.0.1:8765'
admin = secrets.token_urlsafe(32)
games = library()
stream = Stream()
room = {}
players = {}
connections = {}
limits = {}
clock = time.monotonic

@app.middleware('http')
async def local(request,call_next):
    if request.client.host != '127.0.0.1' or request.headers.get('host') != '127.0.0.1:8765':
        from fastapi.responses import Response
        return Response(status_code=403)
    response = await call_next(request)
    response.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
        'Content-Security-Policy':"default-src 'self'; connect-src 'self' ws://127.0.0.1:8765; media-src blob:; frame-ancestors 'none'"})
    return response

for file in ('index.html','app.js','style.css'):
    def route(name):
        async def serve():
            return FileResponse(ROOT/name)
        return serve
    app.add_api_route('/' if file=='index.html' else '/'+file,route(file))

async def reset():
    await stream.stop()
    for ws in list(connections.values()):
        await ws.close()
    room.clear()
    players.clear()
    connections.clear()

def info():
    return dict(room=room,players=[dict(slot=i,name=p['name'],ready=p['ready'],
        online=i in connections,pad=p['pad']) for i,p in players.items()],
        running=bool(stream.process),stats=stream.stats,error=stream.error,system=system)

system = {}
async def monitor():
    last = 0
    while True:
        await asyncio.sleep(.5)
        now = clock()
        if now-last > 2:
            last = now
            system['cpu'] = psutil.cpu_percent()
            try:
                gpu = await asyncio.to_thread(subprocess.check_output,
                    ['nvidia-smi','--query-gpu=utilization.gpu,utilization.encoder','--format=csv,noheader,nounits'],timeout=2)
                system['gpu'],system['nvenc'] = gpu.decode().strip().split(', ')
            except (OSError,subprocess.SubprocessError,ValueError):
                system['gpu'] = system['nvenc'] = '?'
        for i,p in list(players.items()):
            if now-p['input'] > .35 and p['active']:
                stream.pad(i,{})
                p['active'] = False
            if i not in connections and now-p['seen'] > 90:
                if not i:
                    await reset()
                    break
                players.pop(i)
        if room and now > room['until']:
            await reset()
        for ws in list(connections.values()):
            try:
                await asyncio.wait_for(ws.send_json(info()),.4)
            except Exception:
                await ws.close()

@app.on_event('startup')
async def startup():
    app.state.monitor = asyncio.create_task(monitor())

@app.on_event('shutdown')
async def shutdown():
    app.state.monitor.cancel()
    await reset()

def valid(state):
    keys,xy = state.get('keys'),state.get('xy')
    return (isinstance(keys,list) and len(keys)<=16 and all(type(k)==int and 0<=k<16 for k in keys)
        and isinstance(xy,list) and len(xy)==2 and all(type(x)==int and abs(x)<=32767 for x in xy))

@app.websocket('/lobby')
async def lobby(ws:WebSocket):
    if ws.client.host!='127.0.0.1' or ws.headers.get('origin')!=origin or ws.headers.get('host')!='127.0.0.1:8765':
        return await ws.close()
    await ws.accept()
    slot = None
    host = False
    seq = -1
    recent = []
    def receive(msg,ch):
        nonlocal seq
        if connections.get(slot)!=ws or not isinstance(msg,str) or len(msg)>400:
            return
        now = clock()
        while recent and now-recent[0]>1:
            recent.pop(0)
        if len(recent)>=180:
            return
        recent.append(now)
        try:
            state = json.loads(msg)
            n = state['seq']
            if type(n)!=int or n<=seq or not valid(state):
                return
            seq = n
            p = players[slot]
            p.update(input=now,active=True,pad=state.get('pad') is True)
            stream.pad(slot,state)
            if n%10==0:
                ch.send(str(n))
        except (ValueError,KeyError,TypeError,AttributeError):
            pass
    try:
        hello = await asyncio.wait_for(ws.receive_json(),5)
        host = secrets.compare_digest(str(hello.get('admin','')).encode(),admin.encode())
        await ws.send_json(dict(host=host,games=[dict(key=k,title=v[1],console='Nintendo 64',available=DLL.exists()) for k,v in games.items()]))
        while True:
            msg = await ws.receive_json()
            action = msg.get('op')
            now = clock()
            history = limits.setdefault(ws,[])
            history[:] = [t for t in history if now-t<1]
            if len(history)>=12:
                break
            history.append(now)
            if slot is None:
                if action=='create' and host and not room and msg.get('key') in games:
                    room.update(key=msg['key'],code=secrets.token_hex(5).upper(),until=now+14400)
                    slot = 0
                elif action=='resume' and room:
                    slot = next((i for i,p in players.items() if i not in connections and
                        secrets.compare_digest(p['token'].encode(),str(msg.get('token','')).encode()) and (i or host)),None)
                elif action=='join' and room and msg.get('code')==room['code']:
                    slot = next((i for i in range(1,4) if i not in players),None)
                if slot is None:
                    await ws.send_json(dict(error='Room unavailable, full or expired',clear=True))
                    continue
                if slot not in players:
                    players[slot] = dict(name=str(msg.get('name','')).strip()[:24] or f'Player {slot+1}',
                        token=secrets.token_urlsafe(32),ready=False,pad=False,input=0,active=False,seen=now)
                connections[slot] = ws
                await ws.send_json(dict(slot=slot,token=players[slot]['token'],**info()))
            elif action=='ready':
                players[slot]['ready'] = not players[slot]['ready']
            elif action=='offer' and slot not in stream.peers:
                answer = await stream.offer(slot,msg['sdp'],receive)
                await ws.send_json(dict(answer=answer))
            elif action=='leave':
                if slot==0:
                    await reset()
                else:
                    players.pop(slot)
                break
            elif slot==0 and host:
                if action=='start' and all(p['ready'] for p in players.values()):
                    h,f,b = msg.get('height'),msg.get('fps'),msg.get('mbps')
                    if h in (480,720,1080) and f in (30,60) and b in (2,5,8):
                        await stream.start(room['key'],h,f,b*1000000)
                elif action=='stop':
                    await stream.stop()
                    for p in players.values():
                        p['ready'] = False
    except (WebSocketDisconnect,ValueError,KeyError,TypeError,RuntimeError,asyncio.TimeoutError,AttributeError):
        pass
    finally:
        limits.pop(ws,None)
        if connections.get(slot)==ws:
            stream.pad(slot,{})
            if slot in players:
                players[slot].update(seen=clock(),pad=False,active=False,ready=False)
            await stream.disconnect(slot)
            connections.pop(slot,None)

if __name__=='__main__':
    url = origin+'/#'+admin
    if '--test' in sys.argv:
        os.environ['ARCADE_TEST']='1'
        (ROOT/'runtime'/'test.url').write_text(url)
    else:
        import threading
        threading.Timer(1,webbrowser.open,args=[url]).start()
    uvicorn.run(app,host='127.0.0.1',port=8765,ws_max_size=32768,proxy_headers=False)
