from playwright.sync_api import sync_playwright
from pathlib import Path
import time,sys,json

gc = '--gamecube' in sys.argv
url = Path('runtime/test.url').read_text()
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome',args=[
        '--disable-background-timer-throttling','--disable-renderer-backgrounding','--autoplay-policy=no-user-gesture-required'])
    pages = [browser.new_page() for _ in range(4)]
    errors=[]
    for i,page in enumerate(pages):
        page.on('pageerror',lambda e:errors.append(str(e)))
        if i:
            host=pages[0]
            if i==1:
                host.locator('summary').first.click()
                host.get_by_placeholder('https://').fill('http://127.0.0.1:8766')
                host.get_by_text('Use address').click()
                host.get_by_text('Copy guest address').wait_for(state='attached',timeout=5000)
                if not host.get_by_text('Copy guest address').is_visible():
                    host.get_by_text('Guest invitations').click()
                host.get_by_text('Create one-use link').click()
                host.get_by_label('Guest invitation').wait_for(timeout=5000)
                link=host.get_by_label('Guest invitation').input_value()
                guest_code=link.split('#')[1]
            page.add_init_script("""(()=>{
                const Original=window.WebSocket
                window.WebSocket=class extends Original {
                    set onmessage(fn){
                        if(!this.url.endsWith('/media')){super.onmessage=fn;return}
                        let last=0
                        super.onmessage=e=>{
                            const now=performance.now()
                            const wait=window.simulate ? 30+(Math.random()<.01?100:0) : 0
                            last=Math.max(last,now+wait)
                            setTimeout(()=>fn(e),last-now)
                        }
                    }
                }
            })()""")
            page.goto(link if i==1 else link.split('#')[0])
            if i>1:
                page.get_by_placeholder('Guest code').fill(code.lower())
        else:
            page.goto(url)
        page.get_by_placeholder('Player name').fill('Test '+str(i))
        if not i:
            title = 'Mario Party 6' if gc else 'Mario Party (USA)'
            page.locator('article').filter(has_text=title).get_by_text('Create room').click(timeout=10000)
            code = page.locator('code').inner_text(timeout=10000)
        else:
            assert page.get_by_placeholder('Room code').count()==0
            page.get_by_text('Join room').click()
        page.get_by_text('Ready',exact=True).click(timeout=10000)
        page.get_by_text('Unready',exact=True).wait_for(timeout=5000)
        host_page = pages[0]
        host_page.locator('aside').nth(i).get_by_text('Keyboard · Ready').wait_for(timeout=5000)
    host = pages[0]
    denied=browser.new_page()
    denied.goto(link.split('#')[0])
    denied.get_by_placeholder('Guest code').fill(guest_code)
    denied.get_by_text('Join room').click()
    denied.get_by_role('alert').wait_for(timeout=5000)
    print('replayed invitation rejected')
    denied.close()
    assert pages[1].get_by_text('Launch').count()==0
    assert pages[1].get_by_text('2×',exact=True).count()==0
    assert host.locator('code').inner_text()==code
    print('shared code accepted by two players')
    host.context.grant_permissions(['clipboard-read','clipboard-write'])
    host.get_by_text('Copy guest code').click()
    assert host.evaluate('()=>navigator.clipboard.readText()')==code
    host.get_by_text('Copy one-use link').click()
    assert host.evaluate('()=>navigator.clipboard.readText()')==link
    print('copy buttons passed')
    print('slots',host.locator('aside').all_inner_texts()[:4])
    host.get_by_text('Launch').click(timeout=6000)
    for speed in ((2,1) if gc else (2,4,.5,1)):
        host.get_by_text(str(speed)+'×',exact=True).click()
        host.wait_for_function('speed=>window.telemetry?.speed===speed',arg=speed,timeout=6000)
        time.sleep(1.3)
        metrics=host.evaluate('telemetry')
        print('speed',speed,metrics['core'],metrics['fps'])
        assert abs(metrics['core']-60*speed)<10
    if gc:
        for _ in range(7):
            host.keyboard.down('Enter')
            time.sleep(.2)
            host.keyboard.up('Enter')
            time.sleep(1.5)
        for page in pages:
            page.mouse.click(10,10)
    else:
        time.sleep(8)
    for page,key in zip(pages,['Enter','x','z','q']):
        page.keyboard.down(key)
    time.sleep(2)
    print('controls',host.evaluate('telemetry.observed'))
    assert host.evaluate('telemetry.observed')==([[3],[8],[11],[12]] if gc else [[3],[0],[12],[2]])
    for page,key in zip(pages,['Enter','x','z','q']):
        page.keyboard.up(key)
    host.wait_for_function('()=>telemetry.observed.every(keys=>keys.length===0)',timeout=6000)
    pages[2].reload()
    pages[2].get_by_text('Ready',exact=True).wait_for(timeout=10000)
    if gc:
        pages[2].mouse.click(10,10)
    print('reconnected',pages[2].locator('aside').nth(2).inner_text())
    for page in pages:
        page.evaluate("""()=>{const send=window.originalSend=WebSocket.prototype.send;
            WebSocket.prototype.send=function(data){
                if(!data.includes('"pad"'))return send.call(this,data)
                if(Math.random()>.1)setTimeout(()=>send.call(this,data),30)
            }}""")
    for page in pages[1:]:
        page.evaluate('window.simulate=true')
    time.sleep(3)
    print('impairment',host.evaluate('telemetry'))
    for page in pages:
        page.evaluate('()=>{WebSocket.prototype.send=window.originalSend}')
    def check():
        for page in pages:
            stats=page.evaluate('playbackStats')
            print(stats)
            assert stats['frames']>0 and stats['energy']>0
        print(host.evaluate('telemetry'))
    if gc:
        for page in pages:
            page.wait_for_function('()=>playbackStats.energy>0',timeout=18000)
    check()
    for i in range(int(sys.argv[1]) if len(sys.argv)>1 else 1):
        time.sleep(10)
        check()
    host.get_by_text('Stop').click()
    host.get_by_text('Launch').wait_for(timeout=10000)
    if gc:
        # Dolphin's SRAM contains mutable console settings. Compare the game save instead.
        saves = list(Path('runtime/test-saves/gamecube/User/GC').rglob('*GP6E*.gci'))
        save = saves[0] if saves else None
    else:
        save = Path('runtime/test-saves/2829657ea0621877.srm')
    before=save.read_bytes() if save else None
    for page in pages:
        page.get_by_text('Ready',exact=True).click(timeout=10000)
    host.get_by_text('Launch').click(timeout=10000)
    time.sleep(5)
    print('restart',host.evaluate('telemetry'))
    assert host.evaluate('telemetry.core')>50
    pages[1].keyboard.down('x')
    host.wait_for_function('button=>telemetry.observed[1].includes(button)',arg=8 if gc else 0,timeout=6000)
    host.get_by_role('button',name='Remove guests',exact=True).click()
    pages[1].get_by_text('Join room').wait_for(timeout=5000)
    host.wait_for_function('()=>telemetry.observed[1].length===0',timeout=6000)
    assert pages[1].locator('canvas').count()==0
    assert host.locator('code').inner_text()!=code
    print('guest revocation passed')
    host.get_by_text('Stop').click()
    host.get_by_text('Launch').wait_for(timeout=10000)
    if save:
        print('save',len(before),before==save.read_bytes())
        assert before==save.read_bytes()
    else:
        print('No GameCube profile yet. Save comparison skipped.')
    host.get_by_text('Close room').click()
    time.sleep(2)
    assert not errors,errors
    print('done')
