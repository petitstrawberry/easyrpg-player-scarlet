#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Measure PCM emitted by QEMU's virtio-sound device, after its WAV is closed."""
import array,hashlib,json,math,pathlib,re,shutil,struct,sys,wave
def readable_wave(directory):
    raw=directory/'audio-output.wav'
    header=raw.open('rb').read(44)
    # This QEMU WAV backend left placeholder sizes after clean VM exit in
    # the observed runs. Keep that recording byte-for-byte.
    # Finalize only the two length fields in a separate derivative; never
    # generate, trim, resample, or change the captured PCM samples.
    fields=struct.unpack('<4sI4s4sIHHIIHH4sI',header)
    assert fields[0]==b'RIFF' and fields[2:4]==(b'WAVE',b'fmt ')
    assert fields[4:12]==(16,1,2,48000,192000,4,16,b'data'),fields
    if fields[1] and fields[12]:return raw,{'needed':False}
    assert fields[1]==0 and fields[12]==0
    guest=json.loads((directory/'result.json').read_text())
    assert guest['result']=='PASS' and guest['qemu_exit_code']==0,'QEMU must finish before finalizing recording'
    size=raw.stat().st_size-44
    assert size>0 and size%4==0 and size+36<2**32
    target=directory/'audio-output-finalized.wav'
    if target.exists():raise ValueError('Preserve prior derivative; use a fresh evidence directory')
    shutil.copyfile(raw,target)
    with target.open('r+b')as output:
        output.seek(4);output.write(struct.pack('<I',size+36))
        output.seek(40);output.write(struct.pack('<I',size))
    def pcm_sha(path):
        digest=hashlib.sha256()
        with path.open('rb')as data:
            data.seek(44)
            while block:=data.read(1024*1024):digest.update(block)
        return digest.hexdigest()
    assert pcm_sha(raw)==pcm_sha(target)
    return target,{'needed':True,'raw_file':raw.name,
        'raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),
        'reason':'Observed zero RIFF/data lengths after QEMU exit 0; samples present',
        'modified_header_offsets':[4,5,6,7,40,41,42,43],
        'pcm_unchanged_sha256':pcm_sha(raw)}
def check_audio(directory):
    directory=pathlib.Path(directory)
    log=(directory/'serial.log').read_text(errors='replace')
    assert 'AUDIO_PROBE_OK WAV MP3 FM_MIDI SE pause_resume_pitch_fade' in log
    assert 'AUDIO_C_ATEXIT_OK LIFO' in log
    assert 'YUME_AUDIO_SERVER_ALIVE' in log
    assert 'SCARLET_AUDIO_OPEN_FAILED' not in log and 'SCARLET_AUDIO_STREAM_FAILED' not in log
    assert 'Audio format not supported' not in log
    decoders=[dict(zip(['type','frames','peak','energy','file'],row))for row in re.findall(
        r'AUDIO_DECODER type=(\S+) frames=(\d+) peak=(\d+) energy=(\d+) file=([^\r\n]+)',log)]
    assert len(decoders)==3,decoders
    phases=[]
    for kind,name,body in re.findall(r'AUDIO_PLAY_BEGIN kind=BGM type=(\S+) file=([^\r\n]+)(.*?)AUDIO_PLAY_END',log,re.S):
        progress=[tuple(map(int,row))for row in re.findall(
            r'SCARLET_AUDIO_PCM written=(\d+) consumed=(\d+) nonzero_buffers=(\d+) peak=(\d+)',body)]
        assert len(progress)>=2 and progress[-1][1]>progress[0][1]
        assert progress[-1][2]>progress[0][2],(kind,progress)
        phases.append({'type':kind,'file':name,'nonzero_buffers_added':progress[-1][2]-progress[0][2],
            'device_consumed_frames_added':progress[-1][1]-progress[0][1]})
    assert {row['type']for row in phases}=={'wav','mp3','midi'}
    closed=[dict(zip(['written','consumed','nonzero_buffers','peak','failed'],row))for row in re.findall(
        r'SCARLET_AUDIO_CLOSED written=(\d+) consumed=(\d+) nonzero_buffers=(\d+) peak=(\d+) failed=(\w+)',log)]
    assert len(closed)>=2,closed # Dedicated probe plus at least one Player process.
    assert all(int(row['consumed'])>48000 and int(row['nonzero_buffers'])>0
        and int(row['peak'])>32 and row['failed']=='false' for row in closed),closed
    path,finalization=readable_wave(directory)
    nonzero=energy=peak=clipped=samples=0
    with wave.open(str(path),'rb')as output:
        assert output.getnchannels()==2 and output.getframerate()==48000 and output.getsampwidth()==2
        frames=output.getnframes()
        while block:=output.readframes(48000):
            values=array.array('h',block)
            if sys.byteorder!='little':values.byteswap()
            samples+=len(values)
            for value in values:
                magnitude=abs(value);nonzero+=value!=0;energy+=value*value
                peak=max(peak,magnitude);clipped+=magnitude>=32767
    assert frames>48000*10 and samples==frames*2 and nonzero>48000 and peak>32
    result={'result':'PASS','output':'Native SAS → /dev/audio0 → virtio-sound → QEMU WAV',
        'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'header_finalization':finalization,
        'sample_rate':48000,'channels':2,'format':'S16LE','frames':frames,
        'duration_seconds':round(frames/48000,3),'nonzero_samples':nonzero,
        'peak':peak,'rms':round(math.sqrt(energy/samples),3),'clipped_samples':clipped,
        'decoders':decoders,'playback_phases':phases,'closed_streams':closed,
        'limitations':['MIDI uses built-in FM synthesis, not the Windows GM sound bank',
            'Captured virtual device output; physical speaker listening not performed']}
    (directory/'audio-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result
if __name__=='__main__':print(json.dumps(check_audio(sys.argv[1]),ensure_ascii=False,indent=2))
