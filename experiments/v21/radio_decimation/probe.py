"""Local A/B of AM decimation geometry, before any product change."""
import inspect,json,time,statistics
import numpy as np
from monitor.v21.radio import am as radio_am
from monitor.v21.radio.stream import AudioResampler

def candidate_class():
    source=inspect.getsource(radio_am.AMDemodulator)
    anchor='rate / factor >= config.bandwidth * 4'
    if source.count(anchor)!=1:raise ValueError('Demodulator baseline changed')
    namespace=dict(vars(radio_am))
    exec(source.replace(anchor,'rate / factor >= config.bandwidth * 2.5'),namespace)
    return namespace['AMDemodulator']

def render(cls,fs,bw,tone,output=40000,interferer=None):
    n=round(fs*.12);t=np.arange(n)/fs;carrier=min(710000,fs*.3)
    values=(1+.5*np.sin(2*np.pi*tone*t))*np.cos(2*np.pi*carrier*t)
    if interferer is not None:
        values+=10*(1+.5*np.sin(2*np.pi*1000*t))*np.cos(2*np.pi*interferer*t)
    d=cls(radio_am.RadioConfig(fs,carrier,bw));r=AudioResampler(d.output_rate,output)
    result=[];began=time.perf_counter()
    for start in range(0,n,8192):result.append(r.process(d.process(values[start:start+8192],start)))
    ms=(time.perf_counter()-began)*1000
    y=np.concatenate(result)[round(.03*output):]
    return y,d,ms

def main():
    candidate=candidate_class();report=[]
    for fs in (160000000/67,1600000):
        for bw in (12000,17000,20000):
            for tone in (1000,bw*.44):
                a,old,ta=render(radio_am.AMDemodulator,fs,bw,tone)
                b,new,tb=render(candidate,fs,bw,tone)
                size=min(len(a),len(b));a=a[:size];b=b[:size]
                report.append(dict(fs=fs,bw=bw,tone=tone,old_stages=[s.factor for s in old.stages],new_stages=[s.factor for s in new.stages],
                    gain_change_db=20*np.log10(np.sqrt(np.mean(b*b))/np.sqrt(np.mean(a*a))),old_ms=ta,new_ms=tb))
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
