#!/usr/bin/env python3
import os, subprocess, wave, json
ROOT='/home/ubuntu/repos/rf-qam-design/demo'
slides=sorted(os.listdir(ROOT+'/slides'))
audios=sorted(os.listdir(ROOT+'/audio'))
sr=44100
# decode mp3s to wav
wavs=[]
for a in audios:
    if not a.endswith('.mp3'):continue
    out=ROOT+'/build/'+a.replace('.mp3','.wav')
    subprocess.run(['ffmpeg','-y','-v','error','-i',ROOT+'/audio/'+a,'-ar',str(sr),'-ac','2',out],check=True)
    wavs.append(out)
# concatenate with 0.65s inter-slide pause, 1s ending pad
params=None;frames=[]
gap=bytes([0])*int(sr*0.65)*4
endpad=bytes([0])*int(sr*1.0)*4
durations=[]
for i,wav in enumerate(wavs):
    with wave.open(wav,'rb') as r:
        params=r.getparams();data=r.readframes(r.getnframes());dur=r.getnframes()/r.getframerate()
    durations.append(dur+0.65)
    frames.append(data);frames.append(gap)
frames.append(endpad)
with wave.open(ROOT+'/build/narration.wav','wb') as out:
    out.setnchannels(2);out.setsampwidth(2);out.setframerate(sr)
    out.writeframes(b''.join(frames))
total=sum(durations)+1.0
print('audio duration',total)
# concat image list
with open(ROOT+'/build/images.txt','w') as f:
    f.write('ffconcat version 1.0\n')
    for i,s in enumerate(slides):
        f.write(f"file '../slides/{s}'\n")
        f.write(f'duration {durations[i]:.3f}\n')
    f.write(f"file '../slides/{slides[-1]}'\n")
subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',ROOT+'/build/images.txt','-vf','fps=30,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','19',ROOT+'/build/video_noaudio.mp4'],check=True)
subprocess.run(['ffmpeg','-y','-v','error','-i',ROOT+'/build/video_noaudio.mp4','-i',ROOT+'/build/narration.wav','-c:v','copy','-c:a','aac','-b:a','160k','-af','afade=t=in:st=0:d=0.4,afade=t=out:st='+f'{total-1.2:.2f}'+':d=1.1','-shortest',ROOT+'/RF_QAM_demo_presentation.mp4'],check=True)
print('done')
