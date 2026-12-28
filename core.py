import ctypes as c
import time
import os
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / 'runtime'
DLL = RUNTIME / 'parallel_n64_libretro.dll'
ROM = Path.home() / 'Downloads' / 'Mario Party' / 'Mario Party (USA).z64'

def library():
    games = {}
    for base in ('Downloads', 'Documents', 'Desktop', 'OneDrive/Desktop', 'OneDrive/Downloads', 'Games', 'ROMs'):
        for path in (Path.home()/base).rglob('*'):
            if path.suffix.lower() not in ('.z64','.v64','.n64') or path.is_symlink():
                continue
            with path.open('rb') as f:
                header = f.read(64)
            if header[:4] == bytes.fromhex('37804012'):
                header = bytes(np.frombuffer(header,'u1').reshape(-1,2)[:,::-1])
            if header[:4] == bytes.fromhex('40123780'):
                header = bytes(np.frombuffer(header,'u1').reshape(-1,4)[:,::-1])
            if header[:4] != bytes.fromhex('80371240'):
                continue
            key = header[16:24].hex()
            title = header[32:52].decode('ascii','replace').strip(' \0')
            games[key] = (path, 'Mario Party (USA)' if title == 'MarioParty' else title)
    return games

P,U,I,B,S = c.c_void_p,c.c_uint,c.c_int,c.c_bool,c.c_size_t

class Game(c.Structure):
    _fields_ = [('path',c.c_char_p),('data',P),('size',S),('meta',c.c_char_p)]

class Variable(c.Structure):
    _fields_ = [('key',c.c_char_p),('value',c.c_char_p)]

class AV(c.Structure):
    _fields_ = [('geometry',U*4),('aspect',c.c_float),('fps',c.c_double),('rate',c.c_double)]

class Retro:
    def __init__(self, path, video, audio, input_state):
        self.dll = d = c.CDLL(str(DLL))
        self.callbacks = []
        self.directory = str(RUNTIME).encode()
        self.pixel = 0
        self.options = {b'parallel-n64-gfxplugin':b'angrylion',
                        b'parallel-n64-rspplugin':b'hle', b'parallel-n64-alt-map':b'enabled'}
        def callback(name, result, *args):
            def register(fn):
                cb = c.CFUNCTYPE(result,*args)(fn)
                self.callbacks.append(cb)
                getattr(d,'retro_set_'+name)(cb)
            return register

        @callback('environment',B,U,P)
        def environment(cmd, ptr):
            if cmd in (9,31,30):
                c.c_char_p.from_address(ptr).value = self.directory
            elif cmd == 10:
                self.pixel = I.from_address(ptr).value
            elif cmd == 15:
                var = Variable.from_address(ptr)
                var.value = self.options.get(var.key)
                return bool(var.value)
            elif cmd in (17,3):
                B.from_address(ptr).value = cmd == 3
            elif cmd == 16:
                vars = c.cast(ptr,c.POINTER(Variable))
                n = 0
                while vars[n].key:
                    self.options.setdefault(vars[n].key, vars[n].value.split(b'; ')[-1].split(b'|')[0])
                    n += 1
            elif cmd == 39:
                U.from_address(ptr).value = 0
            elif cmd not in (1,6,7,8,11,18,32,35,37):
                return False
            return True

        @callback('video_refresh',None,P,U,U,S)
        def refresh(data,w,h,pitch):
            if data and data != P(-1).value:
                size = 4 if self.pixel == 1 else 2
                raw = np.frombuffer(c.string_at(data,h*pitch),'u1').reshape(h,pitch)
                video(raw[:,:w*size].reshape(h,w,size), self.pixel)

        @callback('audio_sample_batch',S,P,S)
        def batch(data,count):
            audio(c.string_at(data,count*4))
            return count

        callback('audio_sample',None,c.c_int16,c.c_int16)(lambda a,b:audio(bytes((c.c_int16*2)(a,b))))
        callback('input_poll',None)(lambda:None)
        callback('input_state',c.c_int16,U,U,U,U)(input_state)
        d.retro_init()
        self.rom = path.read_bytes()
        self.game = Game(str(path).encode(),c.cast(c.c_char_p(self.rom),P),len(self.rom),None)
        if not d.retro_load_game(c.byref(self.game)):
            raise RuntimeError('Core rejected cartridge')
        for port in range(4):
            d.retro_set_controller_port_device(port,1)
        self.av = AV()
        d.retro_get_system_av_info(c.byref(self.av))
        d.retro_get_memory_data.restype = P
        save_dir = RUNTIME / 'test-saves' if os.getenv('ARCADE_TEST')=='1' else RUNTIME
        save_dir.mkdir(exist_ok=True)
        self.save = save_dir / (self.rom[16:24].hex()+'.srm')
        self.memory = d.retro_get_memory_data(0)
        self.size = d.retro_get_memory_size(0)
        if self.memory and self.save.exists():
            data = self.save.read_bytes()
            if len(data) != self.size:
                raise ValueError('Save size mismatch')
            c.memmove(self.memory,data,self.size)

    def flush(self):
        if self.memory and self.size:
            temp = self.save.with_suffix('.tmp')
            temp.write_bytes(c.string_at(self.memory,self.size))
            temp.replace(self.save)

    def close(self):
        self.flush()
        self.dll.retro_unload_game()
        self.dll.retro_deinit()

if __name__ == '__main__':
    frames, samples = [], []
    def video(raw,pixel):
        frames.append((raw.shape,pixel,raw.max()))
    game = Retro(ROM,video,lambda data:samples.append(len(data)),lambda *args:0)
    print(game.av.fps,game.av.rate,game.size,game.options)
    start = time.perf_counter()
    for i in range(300):
        game.dll.retro_run()
    print(time.perf_counter()-start,len(frames),frames[-1:],sum(samples))
    game.close()
