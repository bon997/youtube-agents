import numpy as np, soundfile as sf, json, os
WORK = os.environ.get('EP_WORK', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'work'))
SR=44100
TL=json.load(open(os.path.join(WORK, 'timeline.json')))
TOT=TL[-1]['end']+14.0; n=int(TOT*SR)
rng=np.random.default_rng(3)
def midi(m): return 440*2**((m-69)/12)
def S(sc):
    out=[];prev=''
    for c in sc['caps']:
        if not prev.endswith(':'): out.append(c[0])
        prev=c[2].strip()
    return out
sc={x['id']:x for x in TL}
drums_in = S(sc['hook'])[4]-0.6
BPM=104; beat=60/BPM; bar=4*beat
mus=np.zeros(n); drums=np.zeros(n)
def add(buf, st, sig):
    i=int(st*SR)
    if i>=n or i<0: return
    L=min(len(sig), n-i); buf[i:i+L]+=sig[:L]
def kick():
    L=int(0.35*SR); u=np.arange(L)/SR; f=50+90*np.exp(-u*30)
    return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-u*9)*0.9
def snare():
    L=int(0.25*SR); u=np.arange(L)/SR
    nz=rng.standard_normal(L); nz=nz-np.convolve(nz,np.ones(6)/6,'same')
    return (nz*0.35*np.exp(-u*18)+np.sin(2*np.pi*190*u)*0.3*np.exp(-u*25))
def hat(open_=False):
    L=int((0.18 if open_ else 0.05)*SR); u=np.arange(L)/SR
    nz=rng.standard_normal(L); nz=nz-np.convolve(nz,np.ones(3)/3,'same')
    return nz*0.12*np.exp(-u*(12 if open_ else 60))
K,SN=kick(),snare()
chords=[[45,52,57,60,64],[41,48,53,57,60],[48,55,60,64,67],[43,50,55,59,62]]  # Am F C G
nb=int(TOT/bar)+1
for b in range(nb):
    t0=b*bar; ch=chords[b%4]
    # pad
    s0=int(t0*SR); L=int((bar+0.5)*SR); L=min(L,n-s0)
    if L<=0: break
    u=np.arange(L)/SR; env=np.minimum(1,u/0.3)*np.minimum(1,np.maximum(0,(bar+0.5-u)/0.5))
    pad=sum(np.sin(2*np.pi*midi(m)*u+rng.random()*6)+0.3*np.sin(2*np.pi*midi(m)*1.003*u) for m in ch[1:])*0.025*env
    mus[s0:s0+L]+=pad
    for k_ in range(8):  # 8th note bass + pluck
        st=t0+k_*beat/2
        L2=int(0.28*SR); u2=np.arange(L2)/SR
        bass=np.sin(2*np.pi*midi(ch[0]-12)*u2)*0.11*np.exp(-u2*6) + np.sign(np.sin(2*np.pi*midi(ch[0])*u2))*0.012*np.exp(-u2*10)
        add(mus, st, bass)
        note=[ch[2]+12,ch[3]+12,ch[4]+12,ch[3]+12][k_%4]
        L3=int(0.4*SR); u3=np.arange(L3)/SR
        add(mus, st, (np.sin(2*np.pi*midi(note)*u3)+0.4*np.sin(2*np.pi*2*midi(note)*u3))*0.03*np.exp(-u3*9))
    if t0+bar>drums_in and t0 < TOT-10:
        for q in range(4):
            st=t0+q*beat
            if st<drums_in: continue
            if q in (0,2): add(drums, st, K)
            if q==2 and b%2==1: add(drums, st+beat/2, K*0.7)
            if q in (1,3): add(drums, st, SN)
            add(drums, st+beat/2, hat()); add(drums, st, hat()*0.6)
        if b%8==7: 
            for r in range(4): add(drums, t0+3*beat+r*beat/4, SN*0.5*(r+1)/4)
# sidechain pump from kicks
pump=np.ones(n)
for b in range(nb):
    for q in (0,2):
        st=b*bar+q*beat
        if st<drums_in: continue
        i=int(st*SR); L=int(0.25*SR); L=min(L,n-i)
        if L>0: pump[i:i+L]=np.minimum(pump[i:i+L], 0.55+0.45*np.arange(L)/L)
mus=mus*pump+drums*0.8
# SFX: impacts + risers
sfx=np.zeros(n)
def impact():
    L=int(1.6*SR); u=np.arange(L)/SR; f=40+60*np.exp(-u*8)
    boom=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-u*3.0)
    nz=rng.standard_normal(L); nz=np.convolve(nz,np.ones(30)/30,'same')*np.exp(-u*6)
    return (boom*0.9+nz*1.2)*0.8
def riser(d=1.6):
    L=int(d*SR); u=np.arange(L)/SR
    nz=rng.standard_normal(L); out=np.zeros(L)
    # moving bandpass approx: high-pass noise growing
    sm=np.convolve(nz,np.ones(20)/20,'same'); hp=nz-sm
    tone=np.sin(2*np.pi*np.cumsum(200+800*(u/d)**2)/SR)*0.15
    return (hp*0.18+tone)*(u/d)**2.2
IMP=impact()
hits=[S(sc['title'])[0], S(sc['hook'])[5], S(sc['circles'])[3], S(sc['circles'])[5], S(sc['precision'])[2]+1.6,
      S(sc['einstein'])[0], S(sc['einstein'])[5], S(sc['drift'])[2], S(sc['drift'])[3], S(sc['recap'])[0]]
for h in hits:
    add(sfx, h-1.6, riser()); add(sfx, h, IMP)
# transition whooshes
for x in TL[1:]:
    st=x['start']-0.45; L=int(0.9*SR); u=np.arange(L)/L
    nz=rng.standard_normal(L); nz=np.convolve(nz,np.ones(25)/25,'same')
    add(sfx, st, nz*np.sin(np.pi*u)**2*0.5)
# master fades & end
t=np.arange(n)/SR
mus*=np.minimum(1,t/1.5)*np.minimum(1,(TOT-t)/4)
st=np.stack([mus, np.roll(mus,200)],1)
peak=np.abs(st).max(); st/=peak*1.1
sf.write(os.path.join(WORK, 'music.wav'), st, SR)
sfx/=np.abs(sfx).max()*1.1
sf.write(os.path.join(WORK, 'whoosh.wav'), sfx, SR)
print(TOT, len(hits))
