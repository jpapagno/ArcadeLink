import sys, struct, threading, time, json, os
from fractions import Fraction
import av
import numpy as np
from core import Retro, library, gamecube

source = sys.stdin.buffer
output = os.fdopen(os.dup(1),'wb')
os.dup2(2,1)
clock = time.perf_counter
running = True
requested_speed = speed = 1
pads = [{} for _ in range(4)]
seen = [0]*4
observed = [[] for _ in range(4)]
last_input = [0]*4
latencies = []

def read():
    global running, requested_speed
    for line in source:
        slot, state, sent = json.loads(line)
        if slot == 'speed':
            requested_speed = state
            continue
        pads[slot] = state
        last_input[slot] = sent
    running = False

def input_state(port, device, index, button):
    if port >= 4:
        return 0
    if last_input[port] != seen[port]:
        seen[port] = last_input[port]
        latencies.append((clock()-seen[port])*1000)
    state = pads[port]
    if device == 5 and button < 2:
        if index == 0:
            return state.get('xy',[0,0])[button]
        if gc and index == 1:
            keys = state.get('keys',[])
            return 32767 * ((12 in keys)-(1 in keys) if button==0 else (0 in keys)-(9 in keys))
    mapping = (8,9,12,3,4,5,6,7,0,10,2,13,11,1)
    if gc:
        mapping = (-1,-1,11,3,4,5,6,7,8,-1,12,13,-1,0,9,1)
    pressed = device == 1 and any(mapping[k]==button for k in state.get('keys',[]) if k<len(mapping))
    if pressed and button not in observed[port]:
        observed[port].append(button)
    return int(pressed)

def send(kind, pts, data):
    output.write(struct.pack('<cQI',kind,pts,len(data)))
    output.write(data)
    output.flush()

key, height, fps, bitrate = sys.argv[1:]
path = library()[key][0]
gc = gamecube(path)
height, fps, bitrate = map(int,(height,fps,bitrate))
encoder = av.CodecContext.create('h264_nvenc','w')
encoder.width = height*4//3
encoder.height = height
encoder.pix_fmt = 'yuv420p'
encoder.time_base = Fraction(1,60)
encoder.framerate = Fraction(60)
encoder.bit_rate = bitrate
encoder.gop_size = 60
encoder.max_b_frames = 0
encoder.options = {'preset':'p1','tune':'ull','zerolatency':'1','rc':'cbr','profile':'baseline'}
encoder.open()
frames = frames_sent = 0
ticks = 0
encode_ms = []
capture_ms = []
audio_buffer = bytearray()
audio_pts = 0
audio_phase = 0
next_frame = 0
last_frame = None

def video(raw, pixel):
    global last_frame
    last_frame = raw, pixel

def encode_latest():
    global frames, last_frame, next_frame, frames_sent
    if last_frame is None or ticks < next_frame:
        return
    raw, pixel = last_frame
    last_frame = None
    next_frame = max(next_frame, ticks) + speed * 60 / fps
    start = clock()
    frame = av.VideoFrame.from_ndarray(raw,format='bgra' if pixel == 1 else 'rgb565le')
    frame = frame.reformat(width=encoder.width,height=height,format='yuv420p')
    frame.pts = frames_sent
    frames_sent += 60 // fps
    frame.time_base = encoder.time_base
    capture_ms.append((clock()-start)*1000)
    start = clock()
    packets = encoder.encode(frame)
    encode_ms.append((clock()-start)*1000)
    for packet in packets:
        send(b'v',packet.pts,bytes(packet))
        frames += 1

def audio(data):
    global audio_pts, audio_phase
    ratio = speed * game.av.rate / 32000 if gc else speed
    if ratio == 1:
        audio_buffer.extend(data)
    else:
        # Keep the browser's 32 kHz clock, changing pitch with game speed.
        samples = np.frombuffer(data, dtype=np.uint32)
        positions = np.arange(audio_phase, len(samples), ratio)
        audio_buffer.extend(samples[positions.astype(np.intp)].tobytes())
        audio_phase += len(positions)*ratio - len(samples)
    while len(audio_buffer) >= 2560:
        send(b'a',audio_pts,audio_buffer[:2560])
        del audio_buffer[:2560]
        audio_pts += 640

def mean(values):
    return round(sum(values)/len(values),2) if values else None

game = Retro(path,video,audio,input_state)
threading.Thread(target=read,daemon=True).start()
deadline = report = saved = clock()
last = 0
try:
    while running:
        if speed != requested_speed:
            speed = requested_speed
            next_frame = ticks
            audio_phase = 0
            deadline = clock()
        game.dll.retro_run()
        encode_latest()
        ticks += 1
        now = clock()
        if now-report >= 1:
            stats = dict(speed=speed,fps=round(frames/(now-report),1),core=round((ticks-last)/(now-report),1),
                         encode=mean(encode_ms),capture=mean(capture_ms),input=mean(latencies),
                         ports=seen,observed=observed,encoder='NVENC',audio=audio_pts)
            send(b'm',0,json.dumps(stats).encode())
            report,last,frames = now,ticks,0
            encode_ms.clear()
            capture_ms.clear()
            latencies.clear()
            observed = [[] for _ in range(4)]
        if now-saved > 30:
            game.flush()
            saved = now
        deadline += 1/(game.av.fps*speed)
        wait = deadline-now
        if wait > 0:
            time.sleep(wait)
        elif wait < -.1:
            deadline = now
finally:
    game.close()
