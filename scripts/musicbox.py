"""A Song in a Pin: an original animated cutaway.

Run from the repo root using the purffle renderer dependencies and ffmpeg:
    PYTHONPATH=cloud:vendor/purffle-shorts python3 scripts/musicbox.py voice
    PYTHONPATH=cloud:vendor/purffle-shorts python3 scripts/musicbox.py preview
    PYTHONPATH=cloud:vendor/purffle-shorts python3 scripts/musicbox.py film

Only the voice pass needs Edge TTS. The two graphics passes use the cached
performance in data/work/musicbox and require desktop GL on macOS or EGL on Linux.
"""
import argparse
import json
from math import pi, tau
from pathlib import Path
import subprocess
import wave

import numpy as np

RATE = 48000
FPS = 30
ROOT = Path("data/work/musicbox")
TITLE = "A Song in a Pin"
COPY = """Where does a music box keep its song? Listen twice. I moved just one pin. 🎶

Which note changed? Tell me in the comments.

#MusicBox #HowItWorks #MechanicalMusic #HindiReels #Animation #CuriousMinds"""
# The slash marks a caption cut. Asterisks identify the stressed words.
LINES = [
    ("इस डिब्बे में गाना कहाँ छुपा है?",
     "Is dibbe mein / *gaana* kahaan / chhupa hai?", "Where is the song hidden in this box?"),
    ("ना बैटरी, ना स्पीकर। फिर भी सुनो।",
     "Na *battery,* / na *speaker.* / Phir bhi suno.", "No battery. No speaker. Just listen."),
    ("चाबी घुमाते ही, अंदर की स्प्रिंग कस जाती है।",
     "*Chaabi* ghumate hi / andar ki *spring* / kas jaati hai.", "Turn the key and the spring winds tight."),
    ("अब जैसे जैसे स्प्रिंग खुलती है, ये गियर घूमते हैं।",
     "Ab jaise jaise / *spring* khulti hai, / ye *gear* ghoomte hain.", "As the spring unwinds, it turns these gears."),
    ("और इनके साथ घूमता है ये सुनहरा सिलिंडर।",
     "Aur inke saath / ghoomta hai / ye *sunehra cylinder.*", "They turn this golden cylinder."),
    ("इस पर लगी छोटी छोटी पिन देख रहे हो?",
     "Is par lagi / chhoti chhoti *pin* / dekh rahe ho?", "See the tiny pins on its surface?"),
    ("हर पिन, इस कंघी के एक दाँत को उठाकर छोड़ती है।",
     "Har *pin* / is kanghi ke / ek *daant* ko / uthaakar chhodti hai.", "Each pin lifts one tooth of this comb and lets go."),
    ("दाँत काँपता है, और एक सुर निकलता है।",
     "*Daant* kaanpta hai, / aur ek *sur* / nikalta hai.", "The tooth vibrates and plays a note."),
    ("लंबे दाँत का सुर नीचे। छोटे का, ऊँचा।",
     "Lambe daant ka / sur *neeche.* / Chhote ka, *ooncha.*", "A longer tooth plays lower. A shorter one, higher."),
    ("अब ये चार सुर ध्यान से सुनो।",
     "Ab ye *chaar sur* / dhyaan se suno.", "Listen closely to these four notes."),
    ("सिर्फ़ एक पिन, दो दाँत आगे खिसकाते हैं।",
     "Sirf *ek pin,* / do daant aage / khiskaate hain.", "Let's shift just one pin over by two teeth."),
    ("फिर से सुनो।",
     "Phir se *suno.*", "Listen again."),
    ("पहला, दूसरा, तीसरा, या चौथा? कौन सा सुर बदला?",
     "Pehla, *doosra,* / teesra, ya *chautha?* / Kaun sa *sur* badla?", "First, second, third or fourth? Which note changed?"),
]


def wav(path, pcm):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes((np.clip(pcm, -.99, .99)*32767).astype("<i2").tobytes())


def voice():
    from chintu_render import take
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        clips = list(pool.map(lambda i: take(ROOT, ("narrator_m", *LINES[i][:2]), i), range(len(LINES))))
    starts, ends, samples = [], [], []
    for i, clip in enumerate(clips):
        starts.append(len(samples)/FPS)
        clip = np.r_[np.zeros(2400), clip/32768]
        ends.append(starts[-1]+len(clip)/RATE)
        rest = {1: 1.42, 7: .53, 9: 2.42, 11: 2.42, 12: .43}.get(i, .13)
        frames = int(np.ceil((len(clip)/RATE+rest)*FPS))
        samples.extend(np.pad(clip, (0, frames*1600-len(clip))).reshape(-1, 1600))
    starts.append(len(samples)/FPS)
    print("Timecodes", starts, ends)
    (ROOT/"timing.json").write_text(json.dumps([starts, ends]))
    wav(ROOT/"speech.wav", np.concatenate(samples))


def score(starts, ends):
    # The same event list drives the sound and the visible displacement of each tooth.
    events = [(ends[1]+.03+i*.27, k) for i, k in enumerate([3, 6, 8, 7, 4])]
    events += [(starts[6]+(ends[6]-starts[6])*.885, 5), (ends[7]-.13, 5),
               (starts[8]+(ends[8]-starts[8])*.45, 0), (ends[8]-.1, 10)]
    for scene, notes in ((9, [2, 6, 4, 9]), (11, [2, 6, 6, 9])):
        events.extend((ends[scene]+.18+i*.52, k) for i, k in enumerate(notes))
    return events


def extras(starts, ends):
    def stamp(t):
        seconds, millis = divmod(round(t*1000), 1000)
        return f"00:00:{seconds:02},{millis:03}"
    out = Path("data/out/musicbox")
    out.mkdir(exist_ok=True, parents=True)
    srt = "".join(f"{i+1}\n{stamp(starts[i])} --> {stamp(ends[i])}\n{en}\n\n"
                  for i, (_, _, en) in enumerate(LINES))
    (out/"English.srt").write_text(srt, encoding="utf-8")
    (out/"Instagram.txt").write_text(COPY+"\n", encoding="utf-8")
    script = "\n\n".join(f"{starts[i]:05.2f}  {hi}\n{en}" for i, (hi, _, en) in enumerate(LINES))
    (out/"Script.txt").write_text(TITLE+"\n\n"+script+"\n", encoding="utf-8")


def sound(starts, ends):
    rng = np.random.default_rng(839)
    track = np.zeros(round(starts[-1]*RATE))

    def add(t, sound):
        start = int(t*RATE)
        dest = track[start:start+len(sound)]
        dest += sound[:len(dest)]

    def tick(t, pitch=1, gain=.08):
        u = np.arange(3800)/RATE
        add(t, gain*np.exp(-u*115)*(np.sin(tau*1340*pitch*u)+.54*rng.normal(size=u.size)))

    # Inharmonic partials of a plucked steel tine, then light wooden body resonance.
    for t, k in score(starts, ends):
        freq = 440*2**(([-5, -3, 0, 2, 4, 5, 7, 9, 11, 12, 14][k])/12)
        u = np.arange(RATE*2)/RATE
        env = np.minimum(u*700, 1)*np.exp(-(2.9+.105*k)*u)
        tone = sum(a*np.sin(tau*freq*r*u)*np.exp(-b*u) for r, a, b in
                   [(1, 1, 0), (2, .27, 2), (3.014, .23, 6), (5.98, .24, 14), (8.33, .15, 21)])
        tick(t, 1.4, .055)
        add(t, .32*env*tone)
        add(t+.082, .031*env*tone)
    for i in range(22):
        tick(starts[2]+.05+i*.068, 1+i*.022, .075)
    for i in range(3, 12):
        for t in np.arange(starts[i], ends[i], .185):
            tick(t, rng.uniform(.32, .61), .018)
    for i in (0, 2, 4, 6, 10, 12):
        u = np.arange(23040)/RATE
        noise = np.convolve(rng.normal(size=u.size), np.ones(70)/70, "same")
        add(starts[i], .38*np.sin(pi*u/.48)**2*noise)
    tick(ends[10]-.18, 1.3, .22)
    wav(ROOT/"mechanism.wav", track)
    # Two-pass integrated loudness measurement before muxing.
    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(ROOT/"speech.wav"),
           "-i", str(ROOT/"mechanism.wav"), "-filter_complex"]
    mix = "[0:a][1:a]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.7:LRA=9"
    result = subprocess.run(cmd+[mix+":print_format=json", "-f", "null", "-"],
                            capture_output=True, text=True, check=True)
    stats = json.loads(result.stderr[result.stderr.rfind("{"):result.stderr.rfind("}")+1])
    mix += "".join(f":measured_{key}={stats['input_'+key]}" for key in ("i", "tp", "lra", "thresh"))
    subprocess.run(cmd+[mix+f":offset={stats['target_offset']}:linear=true", "-ar", "48000",
                        str(ROOT/"mix.wav")], check=True, stderr=subprocess.PIPE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pass_name", choices=["voice", "preview", "film"])
    args = parser.parse_args()
    ROOT.mkdir(exist_ok=True, parents=True)
    if args.pass_name == "voice":
        voice()
    else:
        from musicbox_stage import render
        starts, ends = json.loads((ROOT/"timing.json").read_text())
        sound(starts, ends)
        render(ROOT, starts, ends, score(starts, ends), LINES, args.pass_name == "preview")
        if args.pass_name == "film":
            extras(starts, ends)
