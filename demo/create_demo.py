#!/usr/bin/env python3
import os, textwrap, subprocess, wave, math, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT='/home/ubuntu/repos/rf-qam-design'
DEMO=ROOT+'/demo'
FIG=ROOT+'/figures'
W,H=1920,1080
BG=(8,14,28); PANEL=(18,29,52); TEXT=(232,241,255); MUTED=(145,165,198); ACCENT=(88,169,255); GOOD=(55,196,141); WARN=(240,185,79); BAD=(255,100,115)
font=lambda size,bold=False: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)

def wrap(draw,text,font,width):
    words=text.split();lines=[];cur=''
    for word in words:
        test=(cur+' '+word).strip()
        if draw.textlength(test,font=font)<=width:cur=test
        else:
            if cur:lines.append(cur)
            cur=word
    if cur:lines.append(cur)
    return lines

def paste_fit(base,path,box,radius=18,border=(47,68,101)):
    x,y,w,h=box
    im=Image.open(path).convert('RGB')
    im.thumbnail((w,h),Image.Resampling.LANCZOS)
    card=Image.new('RGB',(w,h),PANEL)
    px=x+(w-im.width)//2;py=y+(h-im.height)//2
    card.paste(im,((w-im.width)//2,(h-im.height)//2))
    mask=Image.new('L',(w,h),0);md=ImageDraw.Draw(mask);md.rounded_rectangle([0,0,w,h],radius=radius,fill=255)
    base.paste(card,(x,y),mask)
    d=ImageDraw.Draw(base);d.rounded_rectangle([x,y,x+w,y+h],radius=radius,outline=border,width=2)

def slide(title,subtitle,bullets,image=None,accent=ACCENT,footer=None,imagelayout='right'):
    im=Image.new('RGB',(W,H),BG)
    # subtle gradient strips
    d=ImageDraw.Draw(im)
    for i in range(0,W,8):
        c=(8+int(10*i/W),14+int(12*i/W),28+int(20*i/W))
        d.rectangle([i,0,i+8,H],fill=c)
    d.rectangle([0,0,W,8],fill=accent)
    d.text((80,58),title,font=font(54,True),fill=TEXT)
    if subtitle:
        d.text((82,132),subtitle,font=font(27),fill=MUTED)
    if image:
        if imagelayout=='right':
            paste_fit(im,FIG+'/'+image,(1000,190,840,700))
            tx=90;tw=850
        elif imagelayout=='bottom':
            paste_fit(im,FIG+'/'+image,(230,450,1460,500))
            tx=90;tw=1700
        else:
            paste_fit(im,FIG+'/'+image,(250,210,1420,650))
            tx=90;tw=1700
    else:
        tx=90;tw=1700
    yy=210 if image and imagelayout!='bottom' else (210 if image else 250)
    if imagelayout=='bottom':yy=210
    if not image:yy=270
    bf=font(31)
    for b in bullets:
        lines=wrap(d,b,bf,tw-70)
        d.ellipse([tx,yy+12,tx+13,yy+25],fill=accent)
        for line in lines:
            d.text((tx+35,yy),line,font=bf,fill=TEXT)
            yy+=42
        yy+=18
    if footer:
        d.text((80,H-62),footer,font=font(22),fill=MUTED)
    else:
        d.text((80,H-62),'Bryan Garcia Rodriguez • EEEL 6439 • FIU  •  16-QAM at 2.4 GHz  •  github.com/Tnzr/rf-qam-design',font=font(22),fill=MUTED)
    try:
        qr=Image.open(ROOT+'/assets/github_repo_qr.png').convert('RGB').resize((112,112),Image.Resampling.LANCZOS)
        im.paste(qr,(W-145,H-145))
        d.text((W-178,H-30),'scan for repo',font=font(16),fill=MUTED)
    except Exception:
        pass
    return im

slides=[
dict(file='01_title.png',title='AI-Based End-to-End RF System Design',subtitle='100 Mb/s 16-QAM link at 2.4 GHz',image='webapp_optimized.png',footer='Bryan Garcia Rodriguez  •  EEEL 6439  •  Dr. Elias Alwan  •  FIU  •  github.com/Tnzr/rf-qam-design',bullets=['Quadrature modulation, RRC pulse shaping, path loss, receiver cascade, impairments, and interactive optimization.','Prepared by Bryan Garcia Rodriguez with documented AI-assisted analysis.']),
dict(file='02_architecture.png',title='System Architecture',subtitle='Complex-baseband equivalent design flow',image='c_receiver_schematic.png',imagelayout='bottom',bullets=['Four bits per symbol generate Gray-mapped I and Q four-level rails at 25 MBd.','The receiver cascade includes loss, LNA, filtering, mixing, and programmable gain.','The VCO is modeled as a Microwave Office element; phase noise is injected at the LO.']),
dict(file='03_ber.png',title='BER Requirement',subtitle='Gray-mapped square 16-QAM over AWGN',image='a4_ber_theory.png',bullets=['The exact bit-error expression is evaluated numerically rather than using only the nearest-neighbor approximation.','BER 10⁻⁵ requires Eb/N0 = 13.43 dB, equivalent to Es/N0 = 19.46 dB.','This target becomes the reference for receiver noise and EVM analysis.']),
dict(file='04_spectrum.png',title='Spectrum and Path Loss',subtitle='25 MBd with RRC roll-off 0.35',image='a7_rolloff_spectra.png',bullets=['Occupied bandwidth is (1+α)Rs = 33.75 MHz for α = 0.35.','Higher roll-off factors widen the channel; lower roll-off factors improve spectral efficiency but are harder to implement.','The 90 dB path-loss block reduces a 0 dBm transmit channel to −90 dBm at the receiver.']),
dict(file='05_receiver.png',title='Receiver Noise Budget',subtitle='Commercial-off-the-shelf cascade',image='c1_nf_cascade.png',bullets=['Default cascade: TQP3M9037 LNA, ADL5350 mixer, ADL5240 PGA, plus 2 dB attenuator/filter losses.','Friis calculation gives 26.3 dB gain and 3.48 dB noise figure.','At −90 dBm and 100 Mb/s, thermal noise alone gives input Eb/N0 = 3.98 dB—far below the requirement.']),
dict(file='06_webapp_default.png',title='Interactive Web Application',subtitle='Default configuration reproduces the report',image='webapp_default.png',bullets=['The browser app exposes transmit power, path loss, antenna gain, data rate, temperature, roll-off, component presets, losses, and impairments.','Live outputs include BER, Eb/N0, cascade noise figure, power margin, RRC spectrum, link budget, constellation, and stage table.','The default configuration correctly shows that the link does not close.']),
dict(file='07_webapp_optimized.png',title='Automatic Optimization',subtitle='Minimum transmit power subject to antenna-gain allowance',image='webapp_optimized.png',bullets=['The optimizer scans component presets, allocates antenna gain, and computes required transmit power.','With 12 dB antenna-gain allowance it selects ZRL-2400LN+, LTC5542, and ADL5240.','The resulting boundary design uses about 0.6 dBm transmit power and closes BER near 10⁻⁵, but with essentially zero margin.']),
dict(file='08_impairments.png',title='Impairment Analysis',subtitle='I/Q mismatch and receiver phase noise',image='d3_phase_noise_constellation.png',bullets=['0.5 dB amplitude mismatch contributes about 2.9 percent deterministic EVM; 0.3 degree phase mismatch contributes only about 0.37 percent.','The specified free-running phase-noise mask is much more severe, producing rotational spreading and about 35.7 percent EVM in the simulated realization.','A cleaner synthesizer or carrier-recovery loop is required before practical deployment.']),
dict(file='09_conclusion.png',title='Design Conclusion',subtitle='What the optimization really means',image='c_link_feasibility.png',bullets=['The original −90 dBm, 100 Mb/s, uncoded 16-QAM configuration is fundamentally thermal-noise limited.','Component substitution gives only a few tenths of a dB improvement; antenna gain, path-loss reduction, transmit power, lower rate, or coding gain are the real closure mechanisms.','The interactive webapp makes these tradeoffs visible and provides a reproducible optimization workflow.']),
dict(file='10_repository.png',title='Open Educational Repository',subtitle='Executable notebooks, report, simulator, and demo assets',image='github_access.png',footer='Bryan Garcia Rodriguez  •  EEEL 6439  •  Dr. Elias Alwan  •  FIU  •  github.com/Tnzr/rf-qam-design',bullets=['The GitHub repository contains the full report, Python and MATLAB-compatible scripts, generated figures, four executed Jupyter notebooks, and the interactive web application.','The static simulator is hosted with GitHub Pages for one-click browser access, and the same app can be launched locally with a single Python HTTP-server command.','Scan either QR code to continue the design exploration or reuse the material for coursework.'])
]

narration=[
"This presentation summarizes an end-to-end sixteen QAM RF system design at two point four gigahertz. The work covers modulation, pulse shaping, path loss, receiver noise, impairments, and an interactive optimization web application.",
"The transmitter groups four serial bits into each sixteen QAM symbol. Gray mapping is used on the in phase and quadrature four level rails, producing a twenty five megabaud symbol rate for a one hundred megabit per second data rate. The receiver chain follows the required cascade: input attenuator, low noise amplifier, filtering, mixer and local oscillator, additional filtering, and programmable gain.",
"The theoretical bit error rate is calculated with the exact Gray mapped square sixteen QAM expression. Solving that expression shows that a bit error rate of ten to the minus five requires an Eb over N zero of thirteen point four three decibels. Because each symbol carries four bits, this is equivalent to an Es over N zero of nineteen point four six decibels.",
"Root raised cosine pulse shaping controls the occupied bandwidth. With roll-off factor zero point three five, the twenty five megabaud signal occupies thirty three point seven five megahertz. The ninety decibel path loss block then reduces the zero dBm transmit channel power to minus ninety dBm at the receiver.",
"The default receiver uses a Qorvo TQP three M nine zero three seven low noise amplifier, an Analog Devices ADL five three five zero mixer, and an ADL five two four zero programmable gain amplifier. The cascade noise figure is three point four eight decibels. However, the fixed input power is the real problem: at minus ninety dBm and one hundred megabits per second, the thermal-noise input Eb over N zero is only three point nine eight decibels.",
"The interactive web application reproduces that default result. It exposes the link and receiver parameters as live controls, then updates the constellation, theoretical B E R curve, R R C spectrum, link budget waterfall, and cascade table. In the default configuration the power margin is minus twelve point nine four decibels, so the link does not close.",
"The auto optimizer searches component presets and allocates antenna gain up to a configurable maximum. With a twelve decibel antenna gain allowance, it selects the Mini-Circuits Z R L twenty four hundred L N plus, the Analog Devices L T C fifty five forty two mixer, and the ADL five two four zero. It closes the link with roughly zero point six dBm transmit power, but this is a boundary solution with essentially no fading or implementation margin.",
"Impairment analysis shows a different limitation. A zero point five decibel I Q amplitude mismatch contributes about two point nine percent deterministic E V M, while a zero point three degree phase mismatch contributes less than half a percent. The specified free-running receiver phase noise is much more damaging, rotating the outer constellation points and raising E V M to about thirty six percent in the simulated realization.",
"The central conclusion is that the original link is thermal-noise infeasible, not merely a component-selection problem. Closing it requires antenna gain, lower path loss, higher transmit power, lower data rate, coding gain, or a combination of those changes. The interactive application makes those tradeoffs immediate and provides a reproducible framework for further RF design exploration.",
"The project is now published as an open educational repository. It includes the report, executable Jupyter notebooks, Python and MATLAB-compatible source, generated figures, and the interactive simulator. The simulator is also hosted with GitHub Pages, so it can be launched directly in a browser. Scan the repository or simulator QR code to explore the design and reproduce the results."
]

os.makedirs(DEMO+'/slides',exist_ok=True)
for spec in slides:
    im=slide(spec['title'],spec['subtitle'],spec['bullets'],spec.get('image'),footer=spec.get('footer'),imagelayout=spec.get('imagelayout','right'))
    im.save(DEMO+'/slides/'+spec['file'],quality=95)

# TTS generation
os.makedirs(DEMO+'/audio',exist_ok=True)
key=os.environ.get('ELEVENLABS_API_KEY')
if key:
    for i,text in enumerate(narration,1):
        out=f'{DEMO}/audio/{i:02d}.mp3'
        if os.path.exists(out) and os.path.getsize(out)>10000: continue
        r=requests.post('https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM',headers={'xi-api-key':key,'Content-Type':'application/json','Accept':'audio/mpeg'},json={'text':text,'model_id':'eleven_multilingual_v2','voice_settings':{'stability':0.52,'similarity_boost':0.78,'style':0.18,'use_speaker_boost':True}},timeout=90)
        r.raise_for_status()
        open(out,'wb').write(r.content)
        print('tts',i,len(r.content))
else:
    raise SystemExit('missing ElevenLabs key')
