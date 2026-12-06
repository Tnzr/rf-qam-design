#!/usr/bin/env python3
"""End-to-end 16-QAM RF system evidence generation.

Uses complex-baseband equivalent simulation; passband spectra are frequency-shifted
to the 2.4 GHz carrier for display. No SciPy dependency is required.
"""
import math
import os
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch

OUT = os.path.join(os.path.dirname(__file__), '..', 'figures')
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(20241206)

FC = 2400e6
RB = 100e6
KBIT = 4
RS = RB / KBIT
ALPHA = 0.35
SPS = 16
FS = RS * SPS

# ---------- utilities ----------
def db(x):
    return 10 * np.log10(np.asarray(x))

def lin(dbv):
    return 10 ** (dbv / 10.0)

def qfunc(x):
    return 0.5 * math.erfc(x / math.sqrt(2))

def ber16_exact(gamma_linear):
    x = math.sqrt(0.8 * gamma_linear)
    return 0.75 * qfunc(x) + 0.5 * qfunc(3*x) - 0.25 * qfunc(5*x)

def solve_ber(target=1e-5):
    lo, hi = 1.0, 100.0
    for _ in range(120):
        mid = 0.5*(lo+hi)
        if ber16_exact(mid) > target:
            lo = mid
        else:
            hi = mid
    return 0.5*(lo+hi)

EBN0_REQ = solve_ber()
EBN0_REQ_DB = 10*math.log10(EBN0_REQ)
ESN0_REQ_DB = EBN0_REQ_DB + 10*math.log10(KBIT)
SNR_OCC_REQ_DB = EBN0_REQ_DB + 10*math.log10(KBIT/(1+ALPHA))

# Cascaded receiver, using vendor data at/near 2.4 GHz.
STAGES = [
    ('Input attenuator', -2.0, 2.0, ''),
    ('Qorvo TQP3M9037 LNA', 19.4, 0.62, 'IIP3 = +11.3 dBm'),
    ('RF bandpass filter', -2.0, 2.0, ''),
    ('ADI ADL5350 mixer', -6.8, 6.5, 'IIP3 = +25 dBm'),
    ('IF bandpass filter', -2.0, 2.0, ''),
    ('ADI ADL5240 PGA', 19.7, 2.9, 'IIP3 = +21.3 dBm'),
]

def cascade_nf(stages):
    ft = lin(stages[0][2])
    gt = lin(stages[0][1])
    rows = [(stages[0][0], stages[0][1], stages[0][2], 10*math.log10(gt), 10*math.log10(ft))]
    for name, g, f, _ in stages[1:]:
        ft += (lin(f)-1)/gt
        gt *= lin(g)
        rows.append((name, g, f, 10*math.log10(gt), 10*math.log10(ft)))
    return rows, 10*math.log10(gt), 10*math.log10(ft)

NF_ROWS, RX_GAIN_DB, RX_NF_DB = cascade_nf(STAGES)
BOLTZ = 1.380649e-23
TEMP = 290.0
P_RX_DBM = -90.0
P_RX_W = 1e-3 * 10**(P_RX_DBM/10)
EBN0_IN = P_RX_W/(RB*BOLTZ*TEMP)
EBN0_IN_DB = 10*math.log10(EBN0_IN)
ESN0_IN_DB = EBN0_IN_DB + 10*math.log10(KBIT)
EBN0_OUT_DB = EBN0_IN_DB - RX_NF_DB
ESN0_OUT_DB = EBN0_OUT_DB + 10*math.log10(KBIT)
POWER_DEFICIT_DB = (EBN0_REQ_DB + RX_NF_DB) - EBN0_IN_DB
P_RX_REQUIRED_DBM = P_RX_DBM + POWER_DEFICIT_DB

# ---------- 16-QAM mapping ----------
def gray4pam(bits2):
    # 00->-3, 01->-1, 11->+1, 10->+3
    b0, b1 = int(bits2[0]), int(bits2[1])
    if (b0, b1) == (0,0): return -3
    if (b0, b1) == (0,1): return -1
    if (b0, b1) == (1,1): return 1
    return 3

def map_bits(bits):
    n = (len(bits)//4)*4
    bits = bits[:n].reshape(-1,4)
    i = np.array([gray4pam(row[:2]) for row in bits], dtype=float)
    q = np.array([gray4pam(row[2:]) for row in bits], dtype=float)
    return (i + 1j*q)/math.sqrt(10.0)

def random_symbols(nsym=8192):
    bits = rng.integers(0,2,nsym*4)
    return map_bits(bits), bits

# ---------- RRC ----------
def rrc_filter(beta, span=10, sps=SPS):
    t = np.arange(-span/2, span/2 + 1/sps, 1/sps, dtype=float)  # symbol units
    h = np.zeros_like(t)
    for idx, tt in enumerate(t):
        if abs(tt) < 1e-12:
            h[idx] = 1 - beta + 4*beta/math.pi
        elif beta > 0 and abs(abs(tt) - 1/(4*beta)) < 1e-9:
            h[idx] = (beta/math.sqrt(2))*((1+2/math.pi)*math.sin(math.pi/(4*beta)) + (1-2/math.pi)*math.cos(math.pi/(4*beta)))
        else:
            num = math.sin(math.pi*tt*(1-beta)) + 4*beta*tt*math.cos(math.pi*tt*(1+beta))
            den = math.pi*tt*(1-(4*beta*tt)**2)
            h[idx] = num/den
    return h / math.sqrt(np.sum(h*h))

def pulse_shape(symbols, beta, sps=SPS):
    up = np.zeros(len(symbols)*sps, dtype=complex)
    up[::sps] = symbols
    h = rrc_filter(beta)
    y = np.convolve(up, h, mode='same')
    return y, h

def welch_complex(x, fs, nperseg=4096):
    nseg = len(x)//nperseg
    x = x[:nseg*nperseg].reshape(nseg, nperseg)
    w = np.hanning(nperseg)
    xw = x*w
    X = np.fft.fftshift(np.fft.fft(xw, axis=1), axes=1)
    scale = fs*np.sum(w*w)
    pxx = np.mean(np.abs(X)**2/scale, axis=0)
    f = np.fft.fftshift(np.fft.fftfreq(nperseg, 1/fs))
    return f, pxx

# ---------- BER plot ----------
def plot_ber():
    ebdb = np.linspace(0,20,800)
    vals=[]
    for v in ebdb:
        vals.append(ber16_exact(lin(v)))
    plt.figure(figsize=(7.2,4.8))
    plt.semilogy(ebdb, vals, lw=2.4, color='#0b5cad', label='Gray-mapped square 16-QAM expression')
    plt.axhline(1e-5, color='0.45', ls='--', lw=1)
    plt.axvline(EBN0_REQ_DB, color='#c43d3d', ls='--', lw=1.4)
    plt.plot([EBN0_REQ_DB],[1e-5],'o',color='#c43d3d',ms=6)
    plt.annotate(f'{EBN0_REQ_DB:.2f} dB at BER $10^{{-5}}$', xy=(EBN0_REQ_DB,1e-5), xytext=(10.4,2e-4),
                 arrowprops=dict(arrowstyle='->',color='#c43d3d'), fontsize=10)
    plt.grid(True, which='both', alpha=.25)
    plt.xlabel('$E_b/N_0$ (dB)')
    plt.ylabel('Bit error rate')
    plt.title('16-QAM theoretical BER versus $E_b/N_0$')
    plt.ylim(1e-8,1)
    plt.legend(loc='lower left', fontsize=9)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'a4_ber_theory.png'),dpi=220)
    plt.close()

# ---------- spectra ----------
def plot_spectra():
    syms,_ = random_symbols(8192)
    plt.figure(figsize=(7.6,5.0))
    bandwidths=[]
    colors=['#555555','#0b5cad','#1c9b6c','#c43d3d']
    for beta,c in zip([0.01,0.35,0.5,1.0],colors):
        x,_=pulse_shape(syms,beta)
        x=x/math.sqrt(np.mean(np.abs(x)**2))
        f,pxx=welch_complex(x,FS)
        mhz=(FC+f)/1e6
        keep=np.abs(f)<=55e6
        plt.plot(mhz[keep],10*np.log10(pxx[keep]*1e6),lw=1.7,color=c,label=fr'$\alpha={beta:g}$, $B=(1+\alpha)R_s={(1+beta)*RS/1e6:.2f}$ MHz')
        bandwidths.append((beta,(1+beta)*RS/1e6))
    plt.axvspan((FC/1e6)-(1+ALPHA)*RS/2e6,(FC/1e6)+(1+ALPHA)*RS/2e6,color='#0b5cad',alpha=.06)
    plt.grid(alpha=.25)
    plt.xlabel('RF frequency (MHz)')
    plt.ylabel('PSD (dBm/MHz, normalized)')
    plt.title('2.4 GHz 16-QAM spectra for RRC roll-off factors')
    plt.legend(fontsize=8.5,loc='lower left')
    plt.xlim(FC/1e6-55,FC/1e6+55)
    plt.ylim(-60,8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'a7_rolloff_spectra.png'),dpi=220)
    plt.close()
    return bandwidths

def plot_tx_and_pathloss():
    syms,_=random_symbols(8192)
    x,_=pulse_shape(syms,ALPHA)
    # Normalize average modulated channel power to 1 mW = 0 dBm.
    x=x/math.sqrt(np.mean(np.abs(x)**2))
    f,pxx=welch_complex(x,FS)
    keep=np.abs(f)<=50e6
    mhz=(FC+f)/1e6
    plt.figure(figsize=(7.4,4.8))
    plt.plot(mhz[keep],10*np.log10(pxx[keep]*1e6),color='#0b5cad',lw=1.8)
    plt.axvline(FC/1e6,color='0.4',ls=':',lw=1)
    plt.grid(alpha=.25)
    plt.xlabel('RF frequency (MHz)')
    plt.ylabel('PSD (dBm/MHz)')
    plt.title('Filtered 16-QAM signal normalized to 0 dBm channel power')
    plt.xlim(FC/1e6-50,FC/1e6+50)
    plt.ylim(-55,5)
    txt='Pulse shaping: RRC, $\\alpha$=0.35\nChannel bandwidth: 33.75 MHz\nAverage channel power: 0 dBm'
    plt.text(0.02,0.03,txt,transform=plt.gca().transAxes,fontsize=9,bbox=dict(facecolor='white',alpha=.85,edgecolor='0.7'))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'a8_tx_0dbm.png'),dpi=220)
    plt.close()

    plt.figure(figsize=(7.4,4.8))
    plt.plot(mhz[keep],10*np.log10(pxx[keep]*1e6),color='#0b5cad',lw=1.8,label='Before 90 dB path loss')
    plt.plot(mhz[keep],10*np.log10(pxx[keep]*1e6)-90,color='#c43d3d',lw=1.8,label='After 90 dB path loss')
    plt.axhline(-90,color='0.35',ls='--',lw=1)
    plt.grid(alpha=.25)
    plt.xlabel('RF frequency (MHz)')
    plt.ylabel('PSD (dBm/MHz)')
    plt.title('Power spectrum before and after the equivalent path-loss block')
    plt.xlim(FC/1e6-50,FC/1e6+50)
    plt.ylim(-150,8)
    plt.legend(fontsize=9)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'b1_pathloss.png'),dpi=220)
    plt.close()

# ---------- diagrams ----------
def box(ax,x,y,w,h,text,fc='#eef4fb',ec='#315d88'):
    ax.add_patch(Rectangle((x,y),w,h,facecolor=fc,edgecolor=ec,lw=1.4,zorder=2))
    ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=8.5,zorder=3)

def arrow(ax,x1,y1,x2,y2):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle='-|>',mutation_scale=10,lw=1.2,color='0.2',zorder=1))

def circle(ax,x,y,text,label):
    ax.add_patch(Circle((x,y),0.045,facecolor='white',edgecolor='#315d88',lw=1.3,zorder=2))
    ax.text(x,y,text,ha='center',va='center',fontsize=9,zorder=3)
    ax.text(x,y-0.085,label,ha='center',va='top',fontsize=7.5)

def plot_mod_demod():
    fig,axs=plt.subplots(2,1,figsize=(9.2,6.3))
    for ax in axs: ax.set_xlim(0,1);ax.set_ylim(0,1);ax.axis('off')
    ax=axs[0]
    ax.text(.02,.93,'Quadrature modulator (16-QAM)',fontweight='bold',fontsize=11)
    box(ax,.03,.55,.15,.18,'Binary data\n100 Mb/s\n(±1 V)')
    box(ax,.23,.55,.15,.18,'Serial-to-parallel\n4 bits/symbol\n25 MBd')
    circle(ax,.47,.64,'×','I multiplier')
    circle(ax,.47,.29,'×','Q multiplier')
    box(ax,.58,.52,.09,.24,'90°\nhybrid')
    circle(ax,.73,.46,'Σ','summer')
    box(ax,.84,.37,.12,.18,'RRC filter\n+ RF PA\n$s(t)$')
    arrow(ax,.18,.64,.23,.64);arrow(ax,.38,.64,.44,.64);arrow(ax,.38,.64,.42,.64);arrow(ax,.42,.64,.42,.32);arrow(ax,.42,.32,.44,.32)
    arrow(ax,.50,.64,.70,.48);arrow(ax,.50,.32,.70,.44);arrow(ax,.67,.64,.60,.64);arrow(ax,.76,.46,.84,.46)
    ax.add_patch(Rectangle((.43,.20),.26,.59,fill=False,edgecolor='#c43d3d',lw=2,zorder=4))
    ax.text(.435,.165,'D1/D2 mismatch insertion',color='#c43d3d',fontsize=7.5)
    ax.text(.625,.82,r'LO: $\cos(2\pi f_ct)$',ha='center',fontsize=8)
    arrow(ax,.625,.78,.625,.70)
    ax.text(.25,.37,'I symbols: Gray 4-PAM\nQ symbols: Gray 4-PAM',fontsize=8)
    ax=axs[1]
    ax.text(.02,.93,'Coherent quadrature demodulator',fontweight='bold',fontsize=11)
    box(ax,.03,.43,.12,.2,'Received\nRF signal')
    circle(ax,.25,.60,'×','I multiplier')
    circle(ax,.25,.28,'×','Q multiplier')
    box(ax,.38,.51,.13,.18,'RRC matched\nfilter / LPF')
    box(ax,.38,.19,.13,.18,'RRC matched\nfilter / LPF')
    box(ax,.59,.35,.14,.24,'Sample at\nsymbol instants')
    box(ax,.79,.35,.16,.24,'16-QAM\nslicer + Gray\ndemapper')
    box(ax,.57,.73,.12,.17,'Carrier/phase\nrecovery VCO')
    arrow(ax,.15,.53,.22,.60);arrow(ax,.15,.53,.22,.28)
    arrow(ax,.28,.60,.38,.60);arrow(ax,.28,.28,.38,.28)
    arrow(ax,.51,.60,.61,.59);arrow(ax,.51,.28,.61,.44)
    arrow(ax,.73,.47,.79,.47)
    arrow(ax,.63,.73,.63,.66);arrow(ax,.63,.73,.31,.63);arrow(ax,.31,.37,.63,.73)
    ax.text(.63,.93,'LO replica with phase-noise/mismatch effects',ha='center',fontsize=8)
    ax.text(.87,.25,'Recovered\n100 Mb/s bits',ha='center',fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'a1_mod_demod_blocks.png'),dpi=220)
    plt.close()

def plot_receiver_schematic():
    fig,ax=plt.subplots(figsize=(10.8,3.1))
    ax.set_xlim(0,1);ax.set_ylim(0,1);ax.axis('off')
    ax.text(.01,.9,'Final receiver cascade at RF = 2.4 GHz',fontweight='bold',fontsize=11)
    labels=[
        'Rx signal\n$-90$ dBm',
        '2 dB\nattenuator\nNF 2 dB',
        'TQP3M9037\nLNA\nG 19.4 dB\nNF 0.62 dB',
        'RF BPF\n2 dB loss',
        'ADL5350\nmixer\nCL 6.8 dB\nNF 6.5 dB',
        'IF BPF\n2 dB loss',
        'ADL5240\nPGA/VGA\nG ≤19.7 dB\nNF 2.9 dB',
        'I/Q demod,\nmatched filter\nand slicer'
    ]
    xs=[.015,.11,.22,.36,.47,.61,.72,.86]
    widths=[.075,.085,.12,.085,.115,.075,.115,.11]
    for x,w,l in zip(xs,widths,labels):
        box(ax,x,.38,w,.3,l,fc='#f7fbff')
    for i in range(len(xs)-1):
        arrow(ax,xs[i]+widths[i],.53,xs[i+1],.53)
    ax.text(.52,.12,'VCO/LO: 2.4 GHz (Microwave Office element); finite phase noise is injected here for Section D.3',ha='center',fontsize=9)
    arrow(ax,.525,.17,.525,.38)
    ax.text(.5,.81,f'Cascade gain = {RX_GAIN_DB:.1f} dB, Friis noise figure = {RX_NF_DB:.2f} dB',ha='center',fontsize=9.5,color='#9c2f2f')
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'c_receiver_schematic.png'),dpi=220)
    plt.close()

# ---------- constellation cases ----------
def awgn_symbols(ref, ebn0_db):
    esn0 = KBIT*lin(ebn0_db)
    pn = 1.0/esn0  # normalized average symbol energy = 1
    noise = math.sqrt(pn/2)*(rng.standard_normal(len(ref))+1j*rng.standard_normal(len(ref)))
    return ref+noise

def evm(rx,ref):
    v=np.mean(np.abs(rx-ref)**2)/np.mean(np.abs(ref)**2)
    return math.sqrt(v),10*math.log10(v)

def plot_constellation_panels(cases, filename, title):
    n=len(cases)
    cols=min(2,n); rows=math.ceil(n/cols)
    fig,axs=plt.subplots(rows,cols,figsize=(5.3*cols,4.8*rows))
    axs=np.atleast_1d(axs).ravel()
    for ax,(label,rx,ref,metrics) in zip(axs,cases):
        ax.scatter(ref.real,ref.imag,s=8,c='white',edgecolors='0.35',linewidths=.4,label='ideal',zorder=2)
        ax.scatter(rx.real,rx.imag,s=8,alpha=.5,c='#0b5cad',label='received',zorder=1)
        ax.axhline(0,color='0.5',lw=.6);ax.axvline(0,color='0.5',lw=.6)
        ax.set_aspect('equal');ax.grid(alpha=.2)
        ax.set_title(label,fontsize=10)
        ax.set_xlabel('I (normalized)');ax.set_ylabel('Q (normalized)')
        ax.text(.02,.97,metrics,transform=ax.transAxes,va='top',fontsize=8.3,bbox=dict(facecolor='white',alpha=.86,edgecolor='0.75'))
        lim=max(1.0,np.percentile(np.abs(np.r_[rx.real,rx.imag]),99.5)*1.15)
        ax.set_xlim(-lim,lim);ax.set_ylim(-lim,lim)
    for ax in axs[n:]:ax.axis('off')
    fig.suptitle(title,fontsize=12,fontweight='bold')
    plt.tight_layout(rect=[0,0,1,.96])
    plt.savefig(os.path.join(OUT,filename),dpi=220)
    plt.close()

def amplitude_mismatch(ref, mismatch_db=0.5):
    ratio=10**(mismatch_db/20)
    gi=math.sqrt(ratio);gq=1/math.sqrt(ratio) # total I/Q gain ratio is mismatch_db
    return ref.real*gi+1j*ref.imag*gq

def phase_mismatch(ref, deg=0.3):
    d=math.radians(deg)
    # Nonorthogonal transmitted Q axis projected onto ideal orthogonal receiver axes.
    i=ref.real + ref.imag*math.sin(d)
    q=ref.imag*math.cos(d)
    return i+1j*q

def synthesize_phase_noise(t, seed=2):
    """Synthesize a phase process consistent with the specified three-point SSB mask.

    Uses a log-log interpolated mask and independent narrowband phase-noise oscillators.
    This is a compact engineering approximation suitable for constellation visualization.
    """
    rr=np.random.default_rng(seed)
    # Logarithmic frequency grid; bandwidth represented by geometric cell width.
    freqs=np.exp(np.linspace(math.log(100),math.log(1.2e6),420))
    fm=np.array([1e3,1e4,1e6])
    lm=np.array([-30,-75,-120])
    # Extend with steep low-frequency ordering and -20 dB/decade beyond 1 MHz.
    logL=np.interp(np.log10(freqs),np.log10(fm),lm,left=lm[0],right=lm[-1])
    beyond=freqs>1e6
    logL[beyond]=lm[-1]-20*np.log10(freqs[beyond]/1e6)
    L=10**(logL/10)
    sphi=2*L  # one-sided phase PSD, rad^2/Hz, small-angle relation
    df=np.zeros_like(freqs)
    df[1:-1]=(freqs[2:]-freqs[:-2])/2
    df[0]=freqs[1]-freqs[0];df[-1]=freqs[-1]-freqs[-2]
    power=sphi*df
    phases=rr.uniform(0,2*np.pi,len(freqs))
    phi=np.zeros_like(t)
    # Chunked oscillator sum.
    for f,a,p in zip(freqs,np.sqrt(2*power),phases):
        phi += a*np.cos(2*np.pi*f*t+p)
    return phi, freqs, L

def plot_phase_noise_and_constellation():
    nsym=2500
    ref,_=random_symbols(nsym)
    # Sample phase noise at symbol centers; include intra-symbol filtering only approximately.
    t=np.arange(nsym)/RS
    phi,fm,L=synthesized=synthesize_phase_noise(t)
    # Normalize theoretical mask integration and use the realization as generated.
    jitter_deg=math.degrees(np.std(phi-np.mean(phi)))
    rotated=ref*np.exp(1j*phi)
    noisy=awgn_symbols(rotated,EBN0_REQ_DB)
    ev,edb=evm(noisy,ref)
    plot_constellation_panels([
        (f'LO phase-noise mask applied\nresidual realization σφ≈{jitter_deg:.2f}°',noisy,ref,f'EVM rms = {100*ev:.1f}%\nEVM = {edb:.2f} dB')
    ],'d3_phase_noise_constellation.png','D3 — Constellation with receiver LO phase noise')
    plt.figure(figsize=(7.2,4.5))
    maskf=np.array([1e3,1e4,1e6]);maskl=np.array([-30,-75,-120])
    plt.semilogx(fm,10*np.log10(L),color='#0b5cad',lw=1.6,label='synthesized approximation')
    plt.semilogx(maskf,maskl,'o',color='#c43d3d',ms=6,label='specified mask points')
    plt.grid(True,which='both',alpha=.25)
    plt.xlabel('Offset frequency (Hz)');plt.ylabel('$\\mathcal{L}(f)$ (dBc/Hz)')
    plt.title('Receiver VCO phase-noise mask used in the simulation')
    plt.legend();plt.tight_layout()
    plt.savefig(os.path.join(OUT,'d3_phase_noise_mask.png'),dpi=220)
    plt.close()
    return jitter_deg,ev,edb

def plot_receiver_results():
    ref,_=random_symbols(2400)
    target=awgn_symbols(ref,EBN0_REQ_DB)
    physical=awgn_symbols(ref,EBN0_OUT_DB)
    ev_t,edb_t=evm(target,ref)
    ev_p,edb_p=evm(physical,ref)
    plot_constellation_panels([
        (f'Required-link reference\n$E_b/N_0$={EBN0_REQ_DB:.2f} dB',target,ref,f'EVM rms = {100*ev_t:.1f}%\n$E_s/N_0$ = {ESN0_REQ_DB:.2f} dB'),
        (f'Physical cascade output\nNF={RX_NF_DB:.2f} dB',physical,ref,f'EVM rms = {100*ev_p:.1f}%\n$E_b/N_0$ = {EBN0_OUT_DB:.2f} dB')
    ],'c2_output_constellation.png','C2 — PGA-output equivalent constellations')

    # D1/D2 at the required target operating point.
    ref2,_=random_symbols(2400)
    amp_tx=amplitude_mismatch(ref2)
    rx_amp=awgn_symbols(amp_tx,EBN0_REQ_DB)
    eva,edba=evm(rx_amp,ref2)
    det_amp,_=evm(amp_tx,ref2)
    plot_constellation_panels([
        ('0.5 dB I/Q amplitude mismatch',rx_amp,ref2,f'EVM rms = {100*eva:.2f}%\nEVM = {edba:.2f} dB\nmismatch-only EVM = {100*det_amp:.2f}%')
    ],'d1_amp_mismatch_constellation.png','D1 — Effect of 0.5 dB transmit I/Q amplitude mismatch')

    ref3,_=random_symbols(2400)
    ph_tx=phase_mismatch(ref3)
    rx_ph=awgn_symbols(ph_tx,EBN0_REQ_DB)
    evq,edbq=evm(rx_ph,ref3)
    det_ph,_=evm(ph_tx,ref3)
    plot_constellation_panels([
        ('0.3° I/Q phase mismatch',rx_ph,ref3,f'EVM rms = {100*evq:.2f}%\nEVM = {edbq:.2f} dB\nmismatch-only EVM = {100*det_ph:.2f}%')
    ],'d2_phase_mismatch_constellation.png','D2 — Effect of 0.3° transmit I/Q phase mismatch')
    return (ev_t,edb_t,ev_p,edb_p,eva,edba,evq,edbq)

def plot_nf_cascade():
    names=[r[0].replace('Qorvo ','').replace('ADI ','') for r in NF_ROWS]
    nf=[r[4] for r in NF_ROWS]
    gains=[r[3] for r in NF_ROWS]
    x=np.arange(len(names))
    fig,ax=plt.subplots(figsize=(8.2,4.5))
    ax.plot(x,nf,'o-',color='#c43d3d',lw=2,label='cumulative NF')
    ax2=ax.twinx()
    ax2.plot(x,gains,'s--',color='#0b5cad',lw=1.5,label='cumulative gain')
    ax.set_xticks(x);ax.set_xticklabels(names,rotation=25,ha='right',fontsize=8)
    ax.set_ylabel('Cumulative noise figure (dB)',color='#c43d3d')
    ax2.set_ylabel('Cumulative gain (dB)',color='#0b5cad')
    ax.grid(alpha=.25)
    ax.set_title('Receiver cascade noise and gain accumulation')
    lines=ax.get_lines()+ax2.get_lines();labs=[l.get_label() for l in lines]
    ax.legend(lines,labs,loc='upper left',fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'c1_nf_cascade.png'),dpi=220)
    plt.close()

def plot_link_feasibility():
    fig,ax=plt.subplots(figsize=(8.0,4.3))
    labels=['Available at\n$-90$ dBm input','After receiver\nNF degradation','Required for\nBER $10^{-5}$']
    vals=[ESN0_IN_DB,ESN0_OUT_DB,ESN0_REQ_DB]
    colors=['#0b5cad','#c43d3d','#1c9b6c']
    bars=ax.bar(labels,vals,color=colors,alpha=.85)
    for b,v in zip(bars,vals): ax.text(b.get_x()+b.get_width()/2,v+.35,f'{v:.2f} dB',ha='center',fontsize=9)
    ax.axhline(ESN0_REQ_DB,color='#1c9b6c',ls='--',lw=1)
    ax.set_ylabel('Symbol SNR $E_s/N_0$ (dB)')
    ax.set_title('Thermal-noise link feasibility at 100 Mb/s and $-90$ dBm')
    ax.set_ylim(0,22)
    ax.grid(axis='y',alpha=.22)
    ax.text(.02,.93,f'Additional received-power requirement with this cascade: {POWER_DEFICIT_DB:.2f} dB\nRequired received power: {P_RX_REQUIRED_DBM:.2f} dBm (ideal receiver: $-80.54$ dBm)',transform=ax.transAxes,va='top',fontsize=9,bbox=dict(facecolor='white',alpha=.88,edgecolor='0.7'))
    plt.tight_layout()
    plt.savefig(os.path.join(OUT,'c_link_feasibility.png'),dpi=220)
    plt.close()

def write_metrics(extra):
    bandwidths=[(0.01,25.25),(0.35,33.75),(0.5,37.5),(1.0,50.0)]
    rows='\n'.join([f'| {n} | {g:.1f} | {f:.2f} | {cg:.2f} | {cf:.2f} |' for n,g,f,cg,cf in NF_ROWS])
    text=f"""# Generated simulation metrics

- Symbol rate: {RS/1e6:.2f} MBd
- Data rate: {RB/1e6:.1f} Mb/s
- RRC alpha 0.35 occupied bandwidth: {(1+ALPHA)*RS/1e6:.2f} MHz
- Exact-expression Eb/N0 for BER 1e-5: {EBN0_REQ_DB:.4f} dB
- Equivalent Es/N0: {ESN0_REQ_DB:.4f} dB
- Equivalent occupied-bandwidth SNR, alpha 0.35: {SNR_OCC_REQ_DB:.4f} dB
- Receiver cascade gain: {RX_GAIN_DB:.3f} dB
- Receiver cascade NF: {RX_NF_DB:.4f} dB
- Input Eb/N0 implied by -90 dBm and 100 Mb/s at 290 K: {EBN0_IN_DB:.4f} dB
- Output Eb/N0 after receiver NF: {EBN0_OUT_DB:.4f} dB
- Required additional received power: {POWER_DEFICIT_DB:.4f} dB
- Required received power with this receiver: {P_RX_REQUIRED_DBM:.4f} dBm

## Bandwidths
{chr(10).join([f'- alpha {a}: {b} MHz' for a,b in bandwidths])}

## Receiver cascade
| Stage | Gain/loss (dB) | NF (dB) | cumulative gain (dB) | cumulative NF (dB) |
|---|---:|---:|---:|---:|
{rows}

## Constellation/impairment metrics
{extra}
"""
    with open(os.path.join(os.path.dirname(__file__),'..','report','generated_metrics.md'),'w') as f:
        f.write(text)

if __name__ == '__main__':
    plot_ber()
    plot_spectra()
    plot_tx_and_pathloss()
    plot_mod_demod()
    plot_receiver_schematic()
    plot_nf_cascade()
    plot_link_feasibility()
    cres=plot_receiver_results()
    pnres=plot_phase_noise_and_constellation()
    extra=f"""- Target/reference EVM: {100*cres[0]:.2f}% ({cres[1]:.2f} dB)
- Physical output EVM: {100*cres[2]:.2f}% ({cres[3]:.2f} dB)
- D1 amplitude mismatch EVM with AWGN: {100*cres[4]:.2f}% ({cres[5]:.2f} dB)
- D2 phase mismatch EVM with AWGN: {100*cres[6]:.2f}% ({cres[7]:.2f} dB)
- D3 phase noise realization sigma: {pnres[0]:.3f} deg; EVM {100*pnres[1]:.2f}% ({pnres[2]:.2f} dB)
"""
    write_metrics(extra)
    print(extra)
    print(f'Eb/N0 req {EBN0_REQ_DB:.3f} dB; cascade NF {RX_NF_DB:.3f} dB; deficit {POWER_DEFICIT_DB:.3f} dB')
