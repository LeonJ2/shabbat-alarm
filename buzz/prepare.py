# copies of the page with a diary, so that the recording can be compared with what the page did
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]
DIARY = """
window.__pretend = min => { store.sure = false; trial = { id:'test', due:Date.now() + min * 6e4, sound:'sunrise', len:10, trial:true }; };
{ let k = ''; const tell = x => { try { webkit.messageHandlers.log.postMessage([Date.now(), x]); } catch {} };
  setInterval(() => { const a = [mode + (steady ? '' : ' starting'), ctx ? ctx.state : '-', live.paused ? 'element PAUSED' : 'element on', navigator.audioSession ? navigator.audioSession.type : '-', ring ? 'RING' : demo ? 'PREVIEW' : '', trouble].filter(Boolean).join(', '); if (a !== k) { k = a; tell(a + (ctx ? ' @' + ctx.currentTime.toFixed(3) : '')); } }, 10); }
"""
for v in sys.argv[2:]:
    shutil.copytree(HERE + '/' + v, out + '/' + v); p = out + '/' + v + '/index.html'; s = open(p).read(); mark = "setTimeout(check, 4e3);\n"; assert s.count(mark) == 1; open(p, 'w').write(s.replace(mark, DIARY))
