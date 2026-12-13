#!/usr/bin/env python3
"""Voices (pipeline step 4, 配音): one audio file per spoken line.

    python voice.py list                                           the voices of params/voices.json
    python voice.py say "月色入户，欣然起行。" --voice zh-CN-YunjianNeural --out line.wav [--rate -8%] [--pitch -4Hz]

The provider is edge-tts (Microsoft's online neural voices; free, no key).  A line is cached by what it says and who
says it: voice + rate + pitch + text -> V_<hash>.wav (script.voice_key), so re-running a story only synthesises the
lines that changed.  Every file is converted to 44.1 kHz mono WAV with the silence at both ends trimmed: Unreal imports
WAV without surprises and the Director paces the dialogue by the real length of the line.

Another provider only has to implement `provider(text, voice, rate, pitch, mp3_path)`; see PROVIDERS.
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HERE = os.path.dirname(os.path.abspath(__file__))
PARAMS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "params", "voices.json")
SW = "EditorToolset.SoundWaveToolset"
TRIM = ("silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.04,areverse,"
        "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.10,areverse")


def catalog():
    with open(PARAMS, encoding="utf-8") as f:
        return json.load(f)


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise RuntimeError("ffmpeg not found: install it or `pip install imageio-ffmpeg`")


async def _edge(text, voice, rate, pitch, mp3):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(mp3)


PROVIDERS = {"edge-tts": _edge}


def to_wav(src, wav, trim=True):
    cmd = [ffmpeg(), "-y", "-loglevel", "error", "-i", src]
    if trim:
        cmd += ["-af", TRIM]
    cmd += ["-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", wav]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(wav) or os.path.getsize(wav) < 2000:
        raise RuntimeError("ffmpeg could not convert %s: %s" % (src, r.stderr[-400:]))
    return wav


def wav_seconds(path):
    import wave
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def synthesize(lines, out_dir, provider="edge-tts", workers=4, retries=3, log=print):
    """lines: [{key, voice, text, rate?, pitch?}] (script.voice_lines) -> ({key: wav path}, [failed keys])."""
    os.makedirs(out_dir, exist_ok=True)
    fn = PROVIDERS[provider]
    done, failed = {}, []
    todo = []
    for l in lines:
        wav = os.path.join(out_dir, l["key"] + ".wav")
        if os.path.exists(wav) and os.path.getsize(wav) > 2000:
            done[l["key"]] = wav
        else:
            todo.append((l, wav))

    async def one(l, wav, sem):
        mp3 = wav[:-4] + ".mp3"
        async with sem:
            err = None
            for attempt in range(retries):
                try:
                    await fn(l["text"], l["voice"], l.get("rate", "+0%"), l.get("pitch", "+0Hz"), mp3)
                    to_wav(mp3, wav)
                    os.remove(mp3)
                    done[l["key"]] = wav
                    return
                except Exception as e:      # network hiccup, throttling: wait a little and try again
                    err = e
                    await asyncio.sleep(1.5 * (attempt + 1))
            failed.append(l["key"])
            log("  WARN voice %s (%s): %s" % (l["key"], l["text"][:20], err))

    async def run():
        sem = asyncio.Semaphore(workers)
        await asyncio.gather(*[one(l, wav, sem) for l, wav in todo])

    if todo:
        asyncio.run(run())
    log("voice: %d lines, %d new, %d failed" % (len(lines), len(todo) - len(failed), len(failed)))
    return done, failed


def import_sounds(ed, files, folder, force=False, loop=False, volume=1.0, log=print):
    """{asset name: wav path} -> {asset name: asset path}. Sounds that are already in the project are kept unless force."""
    have = set(ed.py("E.ensure_dir(%r)\nE.j([str(p).rsplit('/', 1)[-1].split('.')[0] for p in unreal.EditorAssetLibrary.list_assets(%r, False, False)])" % (folder, folder)) or [])
    out, n = {}, 0
    for name, wav in sorted(files.items()):
        path = "%s/%s" % (folder, name)
        if force or name not in have:
            ed.call(SW, "ImportFile", {"folderPath": folder, "assetName": name, "sourceFile": os.path.abspath(wav).replace("\\", "/"), "bReplaceExisting": True, "bSave": True})
            if loop or volume != 1.0:
                ed.py("w = E.load(%r)\nw.set_editor_property('looping', %s)\nw.set_editor_property('volume', %r)\nE.save(w)\n'ok'" % (path, "True" if loop else "False", float(volume)))
            n += 1
        out[name] = path
    log("imported %d sounds into %s (%d already there)" % (n, folder, len(files) - n))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    a = sub.add_parser("say")
    a.add_argument("text")
    a.add_argument("--voice", default="zh-CN-XiaoxiaoNeural")
    a.add_argument("--rate", default="+0%")
    a.add_argument("--pitch", default="+0Hz")
    a.add_argument("--out", default="line.wav")
    args = ap.parse_args()
    if args.cmd == "list":
        for k, v in catalog()["voices"].items():
            print("%-32s %-6s %s" % (k, v["gender"], v["style"]))
    else:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        done, failed = synthesize([{"key": "_say", "voice": args.voice, "rate": args.rate, "pitch": args.pitch, "text": args.text}], out_dir)
        if failed:
            sys.exit(1)
        os.replace(done["_say"], args.out)
        print(args.out, "%.2f s" % wav_seconds(args.out))


if __name__ == "__main__":
    main()
