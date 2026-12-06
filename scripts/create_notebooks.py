#!/usr/bin/env python3
"""Create executed educational notebooks for the RF QAM design repository."""
import os
import nbformat as nbf
from nbclient import NotebookClient

ROOT='/home/ubuntu/repos/rf-qam-design'
OUT=os.path.join(ROOT,'notebooks')
os.makedirs(OUT,exist_ok=True)

intro="""# AI-Based End-to-End 16-QAM RF System Design\n\nThese notebooks are a guided computational companion to the report and interactive web application. They use the same equations and assumptions so the results can be compared directly.\n"""

def md(s): return nbf.v4.new_markdown_cell(s.strip())
def code(s): return nbf.v4.new_code_cell(s.strip())
def write(name,cells):
    nb=nbf.v4.new_notebook()
    nb.metadata['kernelspec']={'display_name':'Python 3','language':'python','name':'python3'}
    nb.metadata['language_info']={'name':'python','pygments_lexer':'ipython3'}
    nb.cells=cells
    path=os.path.join(OUT,name)
    client=NotebookClient(nb,timeout=180,kernel_name='python3',resources={'metadata':{'path':OUT}})
    client.execute()
    nbf.write(nb,path)
    print(path)

common="""
import numpy as np
import matplotlib.pyplot as plt
from math import erf, sqrt, log10
plt.rcParams.update({'figure.figsize':(10,5),'axes.grid':True,'grid.alpha':.3})
def qfunc(x):
    return 0.5*(1-np.vectorize(erf)(np.asarray(x)/np.sqrt(2)))
""".strip()

write('01_16QAM_BER_and_Link_Budget.ipynb',[
md(intro+"\n## Notebook 1 — BER requirement and thermal-noise link budget\n\nLearning goals: evaluate the exact Gray-mapped square 16-QAM BER expression, solve the BER \(10^{-5}\) operating point, and compare the requirement with the thermal-noise limit of the specified 100 Mb/s link."),
code(common+"""

def ber16_exact(gamma_linear):
    x=np.sqrt(0.8*np.asarray(gamma_linear))
    return 0.75*qfunc(x)+0.5*qfunc(3*x)-0.25*qfunc(5*x)

ebn0_db=np.linspace(0,25,600)
ber=ber16_exact(10**(ebn0_db/10))
plt.semilogy(ebn0_db,ber,lw=2)
plt.axhline(1e-5,color='tab:red',ls='--',label='BER = 1e-5')
plt.xlabel('$E_b/N_0$ (dB)'); plt.ylabel('Bit error rate')
plt.title('Gray-mapped square 16-QAM BER in AWGN'); plt.legend(); plt.show()
"""),
md("""The exact expression used here is\n\n\\[\nP_b=\\frac34Q(x)+\\frac12Q(3x)-\\frac14Q(5x),\\qquad x=\\sqrt{\\frac{4E_b}{5N_0}}.\n\\]\n\nBecause the expression is monotone, a scalar bisection search is sufficient for the BER target."""),
code("""
def solve_ebn0(target):
    lo,hi=1e-9,200.0
    for _ in range(120):
        mid=(lo+hi)/2
        if ber16_exact(mid)>target: lo=mid
        else: hi=mid
    return (lo+hi)/2
req_lin=solve_ebn0(1e-5)
req_db=10*np.log10(req_lin)
esn0_db=req_db+10*np.log10(4)
print(f'Required Eb/N0 for BER 1e-5: {req_db:.4f} dB')
print(f'Equivalent Es/N0 for 16-QAM (4 bits/symbol): {esn0_db:.4f} dB')
"""),
md("""The report's key feasibility finding follows directly from the thermal-noise floor. At \(-90\) dBm and 100 Mb/s, the bit energy is too small relative to \(kT\), even before receiver noise figure."""),
code("""
k=1.380649e-23; T=290; bitrate=100e6
prx_dbm=-90
prx_w=10**((prx_dbm-30)/10)
n0=k*T
ebn0_lin=prx_w/(bitrate*n0)
ebn0_db=10*np.log10(ebn0_lin)
print(f'Input Eb/N0 at -90 dBm, 100 Mb/s, 290 K: {ebn0_db:.4f} dB')
print(f'Missing link margin before receiver NF: {req_db-ebn0_db:.4f} dB')
print(f'Required received power for BER target before receiver NF: {prx_dbm+(req_db-ebn0_db):.4f} dBm')
"""),
md("""**Interpretation.** The default link is thermal-noise infeasible. Better components help only by their noise figure; they cannot overcome the missing incident signal energy.""")
])

write('02_RRC_Pulse_Shaping_and_Spectra.ipynb',[
md(intro+"\n## Notebook 2 — Root-raised-cosine pulse shaping and occupied bandwidth\n\nLearning goals: construct an RRC filter, inspect pulse shape, compare spectra for several roll-off factors, and connect the result to \(B=(1+\\alpha)R_s\)."),
code(common+"""

def rrc_filter(alpha, span=8, sps=16):
    t=np.arange(-span/2,span/2+1/sps,1/sps)
    h=np.zeros_like(t,dtype=float)
    for i,ti in enumerate(t):
        if abs(ti)<1e-12:
            h[i]=1-alpha+4*alpha/np.pi
        elif alpha!=0 and abs(abs(ti)-1/(4*alpha))<1e-10:
            h[i]=(alpha/np.sqrt(2))*((1+2/np.pi)*np.sin(np.pi/(4*alpha))+(1-2/np.pi)*np.cos(np.pi/(4*alpha)))
        else:
            num=np.sin(np.pi*ti*(1-alpha))+4*alpha*ti*np.cos(np.pi*ti*(1+alpha))
            den=np.pi*ti*(1-(4*alpha*ti)**2)
            h[i]=num/den
    return h/np.sqrt(np.sum(h**2))

rs=25e6; sps=16
for a in [0.01,0.35,0.5,1.0]:
    h=rrc_filter(a,sps=sps)
    n=np.arange(len(h))-len(h)//2
    plt.plot(n/sps,h,label=f'α={a}')
plt.xlabel('Time (symbols)'); plt.ylabel('Normalized amplitude')
plt.title('RRC impulse responses'); plt.legend(); plt.show()
"""),
md("""The spectrum is estimated by upsampling and pulse-shaping random 16-QAM symbols. The occupied bandwidth is normalized to the symbol rate and converted to MHz using \(R_s=25\) MBd."""),
code("""
def spectrum_for_alpha(alpha,n_symbols=6000,sps=16):
    rng=np.random.default_rng(8)
    levels=np.array([-3,-1,1,3])
    sy=(levels[rng.integers(0,4,n_symbols)]+1j*levels[rng.integers(0,4,n_symbols)])/np.sqrt(10)
    up=np.zeros(n_symbols*sps,dtype=complex); up[::sps]=sy
    h=rrc_filter(alpha,sps=sps)
    x=np.convolve(up,h,'same')
    nfft=32768
    X=np.fft.fftshift(np.fft.fft(x,nfft))
    psd=np.abs(X)**2/(len(x)*sps)
    f=np.fft.fftshift(np.fft.fftfreq(nfft,1/sps))
    return f,10*np.log10(psd/np.max(psd)+1e-16)

plt.figure()
for a in [0.01,0.35,0.5,1.0]:
    f,psd=spectrum_for_alpha(a)
    bw=(1+a)*25.0
    plt.plot(f*25,psd,label=f'α={a}: ideal BW {bw:.2f} MHz')
plt.xlim(-30,30); plt.ylim(-80,3)
plt.xlabel('Frequency normalized to baseband (MHz)'); plt.ylabel('Normalized PSD (dB)')
plt.title('RRC spectra for several roll-off factors'); plt.legend(); plt.show()
"""),
md("""**Conclusion.** Smaller roll-off produces a narrower spectrum but a longer, more implementation-sensitive filter. Larger roll-off simplifies filtering but consumes more bandwidth.""")
])

write('03_Receiver_Cascade_Noise_Figure.ipynb',[
md(intro+"\n## Notebook 3 — Commercial receiver cascade and Friis noise figure\n\nLearning goals: apply the Friis cascade equation, include passive losses, and understand why the first-stage noise figure dominates a receiver cascade."),
code(common+"""

stages=[
 ('Input attenuator',-2.0,2.0,''),
 ('Qorvo TQP3M9037 LNA',19.4,0.62,'IIP3 +11.3 dBm'),
 ('RF bandpass filter',-2.0,2.0,''),
 ('ADI ADL5350 mixer',-6.8,6.5,'IIP3 +25 dBm'),
 ('IF bandpass filter',-2.0,2.0,''),
 ('ADI ADL5240 PGA',19.7,2.9,'IIP3 +21.3 dBm'),
]
print(f"{'Stage':28s} {'Gain dB':>8s} {'NF dB':>8s}  Notes")
for row in stages:
    print(f'{row[0]:28s} {row[1]:8.2f} {row[2]:8.2f}  {row[3]}')
"""),
code("""
f_total=1.0; gain_lin=1.0
cascade=[]
for name,gdb,nfdb,note in stages:
    g=10**(gdb/10); f=10**(nfdb/10)
    f_total += (f-1)/gain_lin
    gain_lin *= g
    cascade.append((name,10*np.log10(f_total),10*np.log10(gain_lin)))
print(f'Cascade gain: {10*np.log10(gain_lin):.3f} dB')
print(f'Cascade noise figure: {10*np.log10(f_total):.4f} dB')
for name,nf,gain in cascade:
    print(f'{name:28s} cumulative NF {nf:5.2f} dB, gain {gain:6.2f} dB')
"""),
code("""
names=[x[0] for x in cascade]; nf=[x[1] for x in cascade]
plt.figure(figsize=(11,5))
plt.plot(range(len(nf)),nf,marker='o',lw=2)
plt.xticks(range(len(nf)),names,rotation=30,ha='right')
plt.ylabel('Cumulative NF (dB)'); plt.title('Noise-figure accumulation through the receiver')
plt.tight_layout(); plt.show()
"""),
code("""
input_ebn0_db=3.9752
output_ebn0_db=input_ebn0_db-cascade[-1][1]
required_db=13.4345
print(f'Output Eb/N0 after receiver NF: {output_ebn0_db:.4f} dB')
print(f'Additional received power required: {required_db-output_ebn0_db:.4f} dB')
print(f'Required received power with this receiver: {-90+(required_db-output_ebn0_db):.4f} dBm')
"""),
md("""**Design lesson.** Noise figure is not a substitute for link budget. Even an ideal noiseless receiver at \(-90\) dBm cannot satisfy the target because the incident energy itself is too low.""")
])

write('04_EVM_IQ_Mismatch_and_Phase_Noise.ipynb',[
md(intro+"\n## Notebook 4 — EVM, I/Q mismatch, and phase noise\n\nLearning goals: quantify error-vector magnitude, see why small I/Q errors reshape the constellation, and compare deterministic mismatch with severe oscillator phase noise."),
code(common+"""

def gray16(n,seed=4):
    rng=np.random.default_rng(seed)
    levels=np.array([-3,-1,1,3])
    i=levels[rng.integers(0,4,n)]/np.sqrt(10)
    q=levels[rng.integers(0,4,n)]/np.sqrt(10)
    return i+1j*q

def evm_percent(x,ref):
    return 100*np.sqrt(np.mean(np.abs(x-ref)**2)/np.mean(np.abs(ref)**2))

n=6000; ref=gray16(n)
awgn_sigma=0.025
rx=ref+(awgn_sigma/np.sqrt(2))*(np.random.default_rng(1).standard_normal(n)+1j*np.random.default_rng(2).standard_normal(n))
print(f'Baseline AWGN realization EVM: {evm_percent(rx,ref):.2f}%')
"""),
code("""
amp_db=0.5
i_scale=10**(amp_db/20); q_scale=10**(-amp_db/20)
amp_rx=(rx.real*i_scale)+1j*(rx.imag*q_scale)
print(f'EVM with 0.5 dB I/Q amplitude mismatch: {evm_percent(amp_rx,ref):.2f}%')
print(f'Deterministic mismatch-only EVM: {evm_percent((ref.real*i_scale)+1j*(ref.imag*q_scale),ref):.2f}%')
plt.figure(figsize=(6,6)); plt.scatter(amp_rx.real,amp_rx.imag,s=3,alpha=.25,label='impaired'); plt.scatter(ref.real,ref.imag,s=20,c='black',label='ideal')
plt.xlim(-1.2,1.2); plt.ylim(-1.2,1.2); plt.title('0.5 dB amplitude mismatch'); plt.legend(); plt.show()
"""),
code("""
phase_deg=0.3
ph=np.deg2rad(phase_deg)
# One quadrature branch offset is a compact first-order model of transmit I/Q phase mismatch.
phase_rx=rx.real+1j*(rx.imag*np.cos(ph)+rx.real*np.sin(ph))
print(f'EVM with 0.3° I/Q phase mismatch: {evm_percent(phase_rx,ref):.2f}%')
plt.figure(figsize=(6,6)); plt.scatter(phase_rx.real,phase_rx.imag,s=3,alpha=.25,label='impaired'); plt.scatter(ref.real,ref.imag,s=20,c='black',label='ideal')
plt.xlim(-1.2,1.2); plt.ylim(-1.2,1.2); plt.title('0.3° I/Q phase mismatch'); plt.legend(); plt.show()
"""),
code("""
rng=np.random.default_rng(10)
# Slow random-walk jitter illustrates rotational spreading from poor free-running phase noise.
sigma_step=np.deg2rad(1.4)
phase_process=np.cumsum(rng.standard_normal(n))*sigma_step
pn_rx=rx*np.exp(1j*phase_process)
print(f'EVM with simulated phase-noise rotation: {evm_percent(pn_rx,ref):.2f}%')
plt.figure(figsize=(6,6)); plt.scatter(pn_rx.real,pn_rx.imag,s=3,alpha=.25,label='phase noise'); plt.scatter(ref.real,ref.imag,s=20,c='black',label='ideal')
plt.xlim(-1.2,1.2); plt.ylim(-1.2,1.2); plt.title('Receiver phase-noise constellation'); plt.legend(); plt.show()
"""),
md("""**Interpretation.** The 0.5 dB amplitude mismatch produces a measurable rectangular compression; the 0.3° phase mismatch is small. The specified phase-noise environment is the dominant impairment because it rotates outer constellation points across decision boundaries.""")
])
