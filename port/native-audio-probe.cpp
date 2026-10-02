// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise the same native mixer/decoders with authorized local game inputs.
#include "platform/scarlet_ui/scarlet_audio.h"
#include "audio_secache.h"
#include "filesystem_stream.h"
#include <fstream>
#include <cstdio>
#include <thread>
#include <chrono>
#include <vector>
#include <algorithm>
#include <cstdlib>

static int finalizer_order=0;
static void FinalA() {finalizer_order=finalizer_order*10+1;}
static void FinalB() {finalizer_order=finalizer_order*10+2;}
static void CheckFinalizers() {
    if (finalizer_order!=21) std::abort();
    std::puts("AUDIO_C_ATEXIT_OK LIFO");
}

static Filesystem_Stream::InputStream Open(const char* path) {
    auto* file = new std::filebuf;
    if (!file->open(path, std::ios::in | std::ios::binary)) {delete file;return Filesystem_Stream::InputStream();}
    return Filesystem_Stream::InputStream(file,path);
}

static bool CheckDecoder(const char* path) {
    auto input = Open(path);
    auto decoder = AudioDecoder::Create(input);
    if (!decoder || !decoder->Open(std::move(input))) return false;
    if (!decoder->SetFormat(48000,AudioDecoder::Format::S16,2)) return false;
    decoder->SetVolume(100);
    decoder->SetPitch(100);
    int frequency,channels;AudioDecoder::Format format;
    decoder->GetFormat(frequency,format,channels);
    if (frequency!=48000 || channels!=2 || format!=AudioDecoder::Format::S16) return false;
    std::vector<int16_t> samples(960);
    uint64_t frames=0,energy=0;int peak=0;
    for (int i=0;i<300;++i) {
        const int bytes=decoder->Decode(reinterpret_cast<uint8_t*>(samples.data()),1920);
        if (bytes<0 || bytes%4) return false;
        for (int j=0;j<bytes/2;++j) {
            int value=samples[j];peak=std::max(peak,std::abs(value));energy+=uint64_t(value*value);
        }
        frames+=bytes/4;
        if (decoder->IsFinished()) break;
    }
    std::printf("AUDIO_DECODER type=%s frames=%llu peak=%d energy=%llu file=%s\n",
        decoder->GetType().c_str(),static_cast<unsigned long long>(frames),peak,
        static_cast<unsigned long long>(energy),path);
    return frames>1000 && peak>32 && energy>10000;
}

extern "C" int main(int argc,char** argv) {
    if (argc!=5) return 2; // WAV BGM, MP3 BGM, MIDI BGM, WAV SE
    if (atexit(CheckFinalizers)||atexit(FinalA)||atexit(FinalB)) return 9;
    Game_ConfigAudio cfg;
    ScarletAudio audio(cfg);
    if (!audio.IsReady()) return 3;
    for (int i=1;i<=3;++i) {
        if (!CheckDecoder(argv[i])) {std::printf("AUDIO_PROBE_FAIL decoder=%d\n",i);return 4;}
        audio.BGM_Play(Open(argv[i]),100,100,0,50);
        std::printf("AUDIO_PLAY_BEGIN kind=BGM type=%s file=%s\n",audio.BGM_GetType().c_str(),argv[i]);
        std::this_thread::sleep_for(std::chrono::seconds(2));
        if (!audio.BGM_IsPlaying() || audio.IsFailed()) return 5;
        audio.BGM_Pause();std::this_thread::sleep_for(std::chrono::milliseconds(150));
        int paused_ticks=audio.BGM_GetTicks();
        std::this_thread::sleep_for(std::chrono::milliseconds(1200));
        if (audio.BGM_GetTicks()!=paused_ticks) return 6;
        audio.BGM_Resume();audio.BGM_Pitch(150);audio.BGM_Volume(60);audio.BGM_Balance(25);
        std::this_thread::sleep_for(std::chrono::milliseconds(500));
        audio.BGM_Fade(150);std::this_thread::sleep_for(std::chrono::milliseconds(250));
        audio.BGM_Stop();std::this_thread::sleep_for(std::chrono::milliseconds(150));
        std::printf("AUDIO_PLAY_END kind=BGM pause_resume_pitch_fade=true file=%s\n",argv[i]);
    }
    auto se=AudioSeCache::Create(Open(argv[4]),argv[4]);
    if (!se) return 7;
    audio.SE_Play(std::move(se),100,100,50);
    std::this_thread::sleep_for(std::chrono::milliseconds(1000));audio.SE_Stop();
    if (audio.IsFailed()) return 8;
    std::puts("AUDIO_PROBE_OK WAV MP3 FM_MIDI SE pause_resume_pitch_fade");
    return 0;
}
