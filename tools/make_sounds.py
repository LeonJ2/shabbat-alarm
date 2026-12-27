"""Renders the alarm sounds. Each file is: 1.5 s silence, exactly 30 s of alarm,
then near-silence to 180 s. The app idles in the quiet part and jumps to the start to ring,
so the alarm ends at 30 s because the audio itself ends."""
import numpy as np, subprocess, wave, os, sys
SR=44100; HEAD=1.5; RING=30.0; TOTAL=180.0
rng=np.random.default_rng(7)
hz=lambda m:440*2**((m-69)/12)
N=int(RING*SR)
def add(buf,t,sig,pan=0.0,g=1.0):
    i=int(t*SR)
    if i>=N: return
    s=sig[:N-i]*g; a=(pan+1)*np.pi/4
    buf[0,i:i+len(s)]+=s*np.cos(a); buf[1,i:i+len(s)]+=s*np.sin(a)
def modal(f,dur,parts,att=.002):
    t=np.arange(int(dur*SR))/SR; o=np.zeros_like(t)
    for r,a,d in parts:
        if f*r<16000: o+=a*np.sin(2*np.pi*f*r*t)*np.exp(-t/d)
    return o*np.minimum(1,t/att)*np.minimum(1,(dur-t)/.03)
marimba=lambda m:modal(hz(m),1.6,[(1,1,.42),(3.93,.28,.11),(9.2,.10,.04),(2,.10,.25)])
bell=lambda m:modal(hz(m),5,[(.5,.25,2.2),(1,1,1.7),(2,.55,1.2),(2.4,.22,.8),(3,.25,.7),(4.2,.14,.4),(5.4,.08,.25)],.003)
def keys(m,dur=1.3):
    t=np.arange(int(dur*SR))/SR; f=hz(m)
    o=np.sin(2*np.pi*f*t+2.2*np.exp(-t/.18)*np.sin(2*np.pi*f*2*t))+.35*np.sin(2*np.pi*f*1.003*t)
    return o*np.exp(-t/.4)*np.minimum(1,t/.004)*np.minimum(1,(dur-t)/.03)
def pluck(m,dur=2.6):
    f=hz(m); n=int(dur*SR); k=np.arange(1,int(min(9000,SR/2)/f)+1); t=np.arange(n)/SR; o=np.zeros(n)
    for h in k: o+=np.sin(np.pi*h*.23)/h*np.sin(2*np.pi*f*h*(1+.00006*h*h)*t)*np.exp(-t*(1.1+.55*h))
    return o*np.minimum(1,t/.0015)*np.minimum(1,(dur-t)/.03)
def beep(f,dur):
    t=np.arange(int(dur*SR))/SR
    o=np.sin(2*np.pi*f*t)+.33*np.sin(6*np.pi*f*t)+.14*np.sin(10*np.pi*f*t)
    return o*np.minimum(1,t/.004)*np.minimum(1,(dur-t)/.008)
def reverb(b,secs,mix):
    n=int(secs*SR); t=np.arange(n)/SR; L=1<<int(np.ceil(np.log2(N+n))); out=b.copy()
    for c in (0,1):
        ir=rng.standard_normal(n)*np.exp(-6.5*t/secs); ir=np.convolve(ir,np.ones(6)/6,'same'); ir/=np.sqrt((ir**2).sum())
        out[c]+=mix*np.fft.irfft(np.fft.rfft(b[c],L)*np.fft.rfft(ir,L),L)[:N]
    return out
def sunrise():
    b=np.zeros((2,N)); s=.19
    bars=[[60,67,72,76,79,76,72,67],[57,64,69,72,76,72,69,64],[65,69,72,77,81,77,72,69],[67,71,74,79,83,79,74,71]]
    for i in range(int(RING/s)):
        bar=bars[(i//16)%4]; m=bar[i%8]+12
        add(b,i*s,marimba(m),.45*np.sin(i*.8),1 if i%4==0 else .72)
        if i%16==0: add(b,i*s,marimba(bar[0]),0,1.0)
    return reverb(b,1.6,.28)
def chimes():
    b=np.zeros((2,N)); tune=[76,72,74,67, 67,74,76,72]; t=0; i=0
    while t<RING:
        add(b,t,bell(tune[i%8]),(-.3,.3)[i%2]); add(b,t,bell(tune[i%8]+12),0,.25)
        i+=1; t+=.62 if i%4 else 1.0
    return reverb(b,2.4,.35)
def classic():
    b=np.zeros((2,N)); t=0
    while t<RING:
        for k in range(4): add(b,t+k*.125,beep(2050,.075)); add(b,t+k*.125,beep(1025,.075),0,.35)
        t+=1.0
    return reverb(b,.35,.10)
def harp():
    b=np.zeros((2,N)); ch=[[48,55,60,64,67,71,74,79],[53,57,60,65,69,72,76,81],[45,52,57,60,64,67,72,76],[43,50,55,59,62,67,71,74]]
    s=.17; per=2.2; bar=0
    while bar*per<RING:
        c=ch[bar%4]
        for i in range(8): add(b,bar*per+i*s,pluck(c[i]+12),-.6+i*.17,.7+.04*i)
        add(b,bar*per+8*s,pluck(c[7]+7+12-7),.4,.9); add(b,bar*per+10*s,pluck(c[5]+12),.1,.85)
        bar+=1
    return reverb(b,2.0,.30)
def bright():
    b=np.zeros((2,N)); pat=[(0,74),(.16,78),(.32,81),(.64,86),(.80,81),(1.12,83),(1.28,86)]; low=[50,55,47,57]; per=1.76; k=0
    while k*per<RING:
        for t,m in pat: add(b,k*per+t,keys(m),.4*np.sin(m),.9)
        add(b,k*per,keys(low[k%4]+12,1.7),0,.8); k+=1
    return reverb(b,1.3,.25)
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','sounds'))
for fn in [f for f in (sunrise,chimes,classic,harp,bright) if len(sys.argv)<2 or f.__name__ in sys.argv[1:]]:
    x=fn(); t=np.arange(N)/SR
    x/=np.sqrt((x**2).mean()); x=np.tanh(x*.30/1.0)          # even loudness, soft limit
    x*=np.minimum(1,.35+.65*t/8)*np.minimum(1,(RING-t)/.6)    # rise over 8 s, close cleanly at 30 s
    x*=(.6 if fn is classic else .89)/np.abs(x).max()
    full=rng.standard_normal((2,int(TOTAL*SR)))*1e-4; h=int(HEAD*SR); full[:,h:h+N]+=x
    pcm=(np.clip(full,-1,1)*32767).astype('<i2').T.tobytes()
    with wave.open('t.wav','wb') as w: w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes(pcm)
    subprocess.run(['ffmpeg','-y','-v','error','-i','t.wav','-b:a','112k',fn.__name__+'.mp3'],check=True)
    # stand-alone 30 s version for the Shortcuts automation
    subprocess.run(['ffmpeg','-y','-v','error','-ss',str(HEAD),'-t',str(RING),'-i','t.wav','-b:a','192k',fn.__name__+'-30.mp3'],check=True)
os.remove('t.wav')
