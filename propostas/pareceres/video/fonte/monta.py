# Trilha sintetizada aqui, mixagem com a narracao, legenda e mp4 final.  uso: python monta.py <pasta de trabalho> <saida.mp4>
import sys,json,wave,subprocess,numpy as np
W,S=sys.argv[1:3];P=json.load(open(W+'/plano.json',encoding='utf-8'));R=48000;N=int(P['total']*R);t=np.arange(N)/R
def le(f):
    w=wave.open(f);return np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(float)/32768
voz=np.zeros(N+R);srt=[];h=lambda s:f'{int(s//3600):02}:{int(s%3600//60):02}:{int(s%60):02},{int(s%1*1000):03}'
for c in P['cenas']:
    for i,(f,q) in enumerate(zip(c['falas'],c['ini'])):
        a=le(f"{W}/voz/corte/{c['id']}_{i}.wav");p=int((c['off']+q)*R);voz[p:p+len(a)]+=a
        srt.append(f"{len(srt)+1}\n{h(c['off']+q)} --> {h(c['off']+q+len(a)/R)}\n{f}\n")
voz=voz[:N];ac=[(45,57,60,64,67),(41,57,60,65,69),(48,55,60,64,71),(43,55,59,62,69)];hz=lambda m:440*2**((m-69)/12)
mus=np.zeros((N,2));D=6.0;k=0
while k*D<P['total']:
    a=int(k*D*R);n=min(int((D+2.5)*R),N-a);x=np.arange(n)/R;env=np.minimum(1,x/1.8)*np.clip((D+2.5-x)/2.5,0,1);c=ac[k%4]
    for j,m in enumerate(c):
        for ch,de in ((0,-.0015),(1,.0015)): mus[a:a+n,ch]+=env*(np.sin(2*np.pi*hz(m)*(1+de)*x)+.25*np.sin(4*np.pi*hz(m)*(1-de)*x))*(.10 if j else .16)
    for j in range(12):
        b=a+int(j*.5*R);n2=min(int(1.4*R),N-b)
        if n2<=0:continue
        x=np.arange(n2)/R;g=np.sin(2*np.pi*hz(c[1+(j*3)%4]+12)*x)*np.exp(-x*4.5)*np.minimum(1,x/.006)*.06;l=.5+.3*np.sin(j);mus[b:b+n2,0]+=g*(1-l);mus[b:b+n2,1]+=g*l
    k+=1
mus/=np.abs(mus).max();m=int(.25*R);e=np.convolve(np.abs(voz)[::480],np.ones(45)/45,'same');duck=np.interp(t,np.arange(len(e))*480/R,1-.55*np.clip(e/.02,0,1))
mus*=(.17*duck*np.minimum(1,t/2)*np.clip((P['total']-t)/3,0,1))[:,None]
def grava(f,a):
    w=wave.open(f,'wb');w.setnchannels(a.shape[1]);w.setsampwidth(2);w.setframerate(R);w.writeframes((np.clip(a,-1,1)*32767).astype(np.int16).tobytes());w.close()
grava(W+'/voz.wav',voz[:,None]);grava(W+'/mus.wav',mus)
open(S.replace('.mp4','.srt'),'w',encoding='utf-8').write('\n'.join(srt))
open(W+'/lista.txt','w').write(''.join(f"file 'cena_{c['id']}.mp4'\n" for c in P['cenas']))
subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-i',W+'/lista.txt','-i',W+'/voz.wav','-i',W+'/mus.wav','-filter_complex','[1:a]highpass=f=80,equalizer=f=220:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1:g=2,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,aformat=channel_layouts=stereo[v];[v][2:a]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=9[a]','-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart',S],check=True)
