from playwright.sync_api import sync_playwright
from pathlib import Path
import time,sys,json

url = Path('runtime/test.url').read_text()
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome',args=['--allow-loopback-in-peer-connection',
        '--disable-background-timer-throttling','--disable-renderer-backgrounding','--autoplay-policy=no-user-gesture-required'])
    pages = [browser.new_page() for _ in range(4)]
    for i,page in enumerate(pages):
        page.on('pageerror',lambda e:print('error',e))
        page.goto(url if not i else url.split('#')[0])
        page.get_by_placeholder('Player name').fill('Test '+str(i))
        if not i:
            page.get_by_text('Create room').click(timeout=10000)
            code = page.locator('code').inner_text(timeout=10000)
        else:
            page.get_by_placeholder('Room code').fill(code)
            page.get_by_text('Join room').click()
        time.sleep(.4)
        page.get_by_text('Ready',exact=True).click(timeout=10000)
    host = pages[0]
    assert pages[1].get_by_text('Launch').count()==0
    host.get_by_text('Launch').click(timeout=6000)
    time.sleep(15)
    for page,key in zip(pages,['Enter','x','z','q']):
        page.keyboard.down(key)
    time.sleep(2)
    print('controls',host.evaluate('telemetry.observed'))
    assert host.evaluate('telemetry.observed')==[[3],[0],[12],[2]]
    for page,key in zip(pages,['Enter','x','z','q']):
        page.keyboard.up(key)
    time.sleep(2)
    assert host.evaluate('telemetry.observed')==[[],[],[],[]]
    pages[2].reload()
    pages[2].get_by_text('Ready',exact=True).wait_for(timeout=10000)
    print('reconnected',pages[2].locator('aside').nth(2).inner_text())
    for page in pages:
        page.evaluate("""()=>{const send=window.originalSend=RTCDataChannel.prototype.send;
            RTCDataChannel.prototype.send=function(data){
                if(Math.random()>.1)setTimeout(()=>send.call(this,data),30)
            }}""")
    time.sleep(3)
    print('impairment',host.evaluate('telemetry'))
    for page in pages:
        page.evaluate('()=>{RTCDataChannel.prototype.send=window.originalSend}')
    def check():
        for page in pages:
            stats=page.evaluate("""async()=>[...(await connection.getStats()).values()].filter(x=>x.type=='inbound-rtp').map(x=>[x.kind,x.framesDecoded,x.totalAudioEnergy,x.packetsLost,x.bytesReceived])""")
            print(stats)
            assert any(s[1] and s[1]>0 for s in stats)
            assert any(s[2] and s[2]>0 for s in stats)
        print(host.evaluate('telemetry'))
    check()
    for i in range(int(sys.argv[1]) if len(sys.argv)>1 else 1):
        time.sleep(10)
        check()
    host.get_by_text('Stop').click()
    host.get_by_text('Launch').wait_for(timeout=10000)
    save=Path('runtime/test-saves/2829657ea0621877.srm')
    before=save.read_bytes()
    for page in pages:
        page.get_by_text('Ready',exact=True).click(timeout=10000)
    host.get_by_text('Launch').click(timeout=10000)
    time.sleep(5)
    print('restart',host.evaluate('telemetry'))
    assert host.evaluate('telemetry.core')>50
    host.get_by_text('Stop').click()
    host.get_by_text('Launch').wait_for(timeout=10000)
    print('save',len(before),before==save.read_bytes())
    assert before==save.read_bytes()
    for page in pages:
        print(page.evaluate('''()=>{let v=document.querySelector("video");return [v?.currentTime,v?.videoWidth,v?.srcObject?.getTracks().map(t=>t.readyState)]}'''))
    host.get_by_text('Close room').click()
    time.sleep(2)
    print('done')
