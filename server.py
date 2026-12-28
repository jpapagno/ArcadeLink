import asyncio, json, secrets, time, subprocess, sys, webbrowser, os
import psutil, uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from stream import Stream, Feed
import re
from contextlib import asynccontextmanager
from collections import deque
from core import ROOT, library, console, available

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(monitor())
    gateway = None
    if guests_enabled:
        cfg = uvicorn.Config(guest,host='127.0.0.1',port=8766,proxy_headers=False,
                             ws_max_size=4096,access_log=False,ws_per_message_deflate=False)
        gateway = uvicorn.Server(cfg)
        gateway_task = asyncio.create_task(gateway.serve())
        while not gateway.started:
            if gateway_task.done():
                await gateway_task
                raise RuntimeError('Guest gateway failed')
            await asyncio.sleep(.02)
    try:
        yield
    finally:
        task.cancel()
        await reset()
        if gateway:
            gateway.should_exit = True
            await gateway_task

app = FastAPI(lifespan=lifespan)
guest = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
guests_enabled = '--guests' in sys.argv or '--test' in sys.argv
guest_origin = 'http://127.0.0.1:8766' if '--test' in sys.argv else ''
invites = set()
failed_joins = deque()
tickets = {}
origin = 'http://127.0.0.1:8765'
admin = secrets.token_urlsafe(32)
games = library()
stream = Stream()
room = {}
players = {}
connections = {}
limits = {}
clock = time.monotonic

@guest.middleware('http')
@app.middleware('http')
async def local(request,call_next):
    expected = guest_origin if request.app is guest else origin
    if not expected or request.client.host != '127.0.0.1' or request.headers.get('host') != expected.split('://')[1]:
        from fastapi.responses import Response
        return Response(status_code=403)
    response = await call_next(request)
    response.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
        'Content-Security-Policy':f"default-src 'self'; connect-src 'self' {expected.replace('http','ws')}; frame-ancestors 'none'; base-uri 'none'"})
    return response

for file in ('index.html','app.js','style.css'):
    def route(name):
        async def serve():
            return FileResponse(ROOT/name)
        return serve
    for service in (app,guest):
        service.add_api_route('/' if file=='index.html' else '/'+file,route(file))

async def detach(slot):
    ws = connections.pop(slot,None)
    if ws is None:
        return
    stream.pad(slot,{})
    for ticket,i in list(tickets.items()):
        if i==slot:
            del tickets[ticket]
    await stream.disconnect(slot)
    if ws.application_state.name=='CONNECTED':
        await ws.close()

async def reset():
    global guest_origin
    if "--test" not in sys.argv:
        guest_origin = ""
    await stream.stop()
    for slot in list(connections):
        await detach(slot)
    invites.clear()
    failed_joins.clear()
    tickets.clear()
    room.clear()
    players.clear()
    connections.clear()

def info():
    return dict(room=room,players=[dict(slot=i,name=p['name'],ready=p['ready'],
        online=i in connections,pad=p['pad']) for i,p in players.items()],
        running=bool(stream.process),stats=stream.stats,error=stream.error,system=system)

system = {}
def public_info(ws):
    data = info()
    if ws.app is guest:
        data['room'] = {'key':room.get('key')}
        data['system'] = {}
        data['stats'] = {k:v for k,v in stream.stats.items() if k not in ('ports','observed')}
    return data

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
                await asyncio.wait_for(ws.send_json(public_info(ws)),.4)
            except Exception:
                await ws.close()



def valid(state):
    keys,xy = state.get('keys'),state.get('xy')
    return (isinstance(keys,list) and len(keys)<=16 and all(type(k)==int and 0<=k<16 for k in keys)
        and isinstance(xy,list) and len(xy)==2 and all(type(x)==int and abs(x)<=32767 for x in xy))

def allowed(ws):
    expected = guest_origin if ws.app is guest else origin
    return (expected and ws.client.host=='127.0.0.1' and ws.headers.get('origin')==expected
            and ws.headers.get('host')==expected.split('://')[1])

@guest.websocket('/media')
@app.websocket('/media')
async def media(ws:WebSocket):
    if not allowed(ws):
        return await ws.close()
    await ws.accept()
    feed = None
    try:
        token = await asyncio.wait_for(ws.receive_text(),5)
        slot = tickets.get(token)
        if slot is None or connections[slot].app is not ws.app or slot in stream.peers:
            return await ws.close()
        del tickets[token]
        feed = stream.peers[slot] = Feed(ws)
        sender = asyncio.create_task(feed.send())
        receiver = asyncio.create_task(ws.receive())
        done, pending = await asyncio.wait([sender,receiver],return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(sender,receiver,return_exceptions=True)
    except (WebSocketDisconnect,asyncio.TimeoutError,KeyError,RuntimeError):
        pass
    finally:
        if feed and stream.peers.get(slot) is feed:
            stream.peers.pop(slot)
            if slot in connections:
                await connections[slot].close()
        if ws.application_state.name=='CONNECTED':
            await ws.close()

@guest.websocket('/lobby')
@app.websocket('/lobby')
async def lobby(ws:WebSocket):
    global guest_origin
    remote = ws.app is guest
    if not allowed(ws):
        return await ws.close()
    await ws.accept()
    slot = None
    host = False
    seq = -1
    recent = []
    async def receive(msg):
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
                await ws.send_json(dict(ack=n))
        except (ValueError,KeyError,TypeError,AttributeError):
            pass
    try:
        hello = await asyncio.wait_for(ws.receive_json(),5)
        host = not remote and secrets.compare_digest(str(hello.get('admin','')).encode(),admin.encode())
        await ws.send_json(dict(host=host,games=[dict(key=k,title=v[1],console=console(v[0]),available=available(v[0])) for k,v in games.items() if not remote or k==room.get("key")],remote=remote,guests=guests_enabled and host))
        while True:
            msg = await ws.receive_json()
            if remote and (ws.headers.get('origin')!=guest_origin or (slot is not None and connections.get(slot)!=ws)):
                break
            action = msg.get('op')
            if action=='pad' and slot is not None:
                await receive(msg.get('state'))
                continue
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
                    slot = next((i for i,p in players.items() if i not in connections and p['remote']==remote and
                        secrets.compare_digest(p['token'].encode(),str(msg.get('token','')).encode()) and (i or host)),None)
                elif action=='join' and room:
                    if remote:
                        while failed_joins and now-failed_joins[0]>60:
                            failed_joins.popleft()
                        if len(failed_joins)>=30:
                            await ws.send_json(dict(error='Too many attempts. Try again in a minute.'))
                            continue
                        if msg.get('invite') != room['code'] and msg.get('invite') not in invites:
                            failed_joins.append(now)
                            await ws.send_json(dict(error='Invalid or used guest code. Ask the host for a new one.'))
                            continue
                    elif msg.get('code')!=room['code']:
                        await ws.send_json(dict(error='Invalid room code'))
                        continue
                    slot = next((i for i in range(1,4) if i not in players),None)
                if slot is None:
                    await ws.send_json(dict(error='Room unavailable, full or expired',clear=True))
                    continue
                if remote and action=='join':
                    invites.discard(msg['invite'])
                if slot not in players:
                    players[slot] = dict(name=str(msg.get('name','')).strip()[:24] or f'Player {slot+1}',
                        remote=remote,token=secrets.token_urlsafe(32),ready=False,pad=False,input=0,active=False,seen=now)
                connections[slot] = ws
                ticket = secrets.token_urlsafe(32)
                tickets[ticket] = slot
                await ws.send_json(dict(slot=slot,token=players[slot]['token'],ticket=ticket,**public_info(ws)))
            elif action=='ready':
                players[slot]['ready'] = not players[slot]['ready']

            elif action=='leave':
                if slot==0:
                    await reset()
                else:
                    players.pop(slot)
                break
            elif slot==0 and host:
                if action=='invite' and guests_enabled:
                    address = msg.get('url','').rstrip('/')
                    if re.fullmatch(r'https://[a-z0-9-]{1,63}\.trycloudflare\.com',address) or ('--test' in sys.argv and address==guest_origin):
                        if guest_origin and guest_origin!=address:
                            await ws.send_json(dict(error='Close the room before changing the guest address'))
                            continue
                        guest_origin = address
                        room['url'] = address
                        if msg.get('registerOnly') is True:
                            await ws.send_json(info())
                            continue
                        if len(invites)>=3:
                            await ws.send_json(dict(error='Remove guests to clear unused links'))
                            continue
                        invite = secrets.token_hex(10).upper()
                        invites.add(invite)
                        await ws.send_json(dict(link=address+'/#'+invite,guestCode='-'.join(invite[i:i+4] for i in range(0,20,4)),error=''))
                    else:
                        await ws.send_json(dict(error='Enter the HTTPS trycloudflare.com address'))
                elif action=='revoke':
                    invites.clear()
                    room['code'] = secrets.token_hex(5).upper()
                    for i,p in list(players.items()):
                        if p['remote']:
                            players.pop(i)
                            await detach(i)
                    await ws.send_json(dict(link='',guestCode=''))
                elif action=='speed' and stream.process:
                    speed = msg.get('speed')
                    if type(speed) in (int,float) and speed in (.5,1,1.5,2,3,4):
                        stream.set_speed(speed)
                elif action=='start' and all(p['ready'] for p in players.values()):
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
            if slot in players:
                players[slot].update(seen=clock(),pad=False,active=False,ready=False)
            await detach(slot)

if __name__=='__main__':
    url = origin+'/#'+admin
    if '--test' in sys.argv:
        os.environ['ARCADE_TEST']='1'
        (ROOT/'runtime'/'test.url').write_text(url)
    else:
        import threading
        threading.Timer(1,webbrowser.open,args=[url]).start()
    uvicorn.run(app,host='127.0.0.1',port=8765,ws_max_size=4096,proxy_headers=False,ws_per_message_deflate=False)
