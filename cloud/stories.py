"""The 15:00 anthology. Each master is a complete story, never a numbered sequel."""
import hashlib
import json
import random
import re
from datetime import date

START = date(2026,12,23)
STYLES = {
    "cinema":"golden light, tracking shots and iris cuts",
    "comic":"halftone, impact cuts and speed lines",
    "snow":"stop-motion, snow and glowing transitions",
    "masala":"wedding colours, crash zooms and confetti",
    "neon":"rain, reflections and light streaks",
    "paper":"layered silhouettes and page wipes",
    "retro":"film gate, grain and shutter cuts",
}
HELP = ("Editing styles · omit for a fresh automatic pick\n"+
        "\n".join(f"{k} — {v}" for k,v in STYLES.items())+
        "\n\n/story A runaway kite finds a friend | paper\n"
        "/style neon sets the next custom video only. /style auto clears it.\n"
        "/reel A surprise reunion | cinema\n"
        "/script 1 | tomorrow 16:10 | The Race | comic\n"
        "I stopped just before the finish line.\n\n"
        "A story or Reel is a private preview. Use /script for exact dialogue at a chosen time.")

# Short spoken beats leave space for visual answers. Camera blocking lives in story_art.
FILMS = [
    ("The Bun Thief","Moti and Rafiq","Would you have chased him?",
     "The baker left one extra bun out every morning after that. Who would you share yours with?",
     "#StreetDogs #Kindness #DogLovers",[
        ("हर सुबह एक बन गायब होता था।","One bun vanished every morning."),
        ("आज रफ़ीक़ ने चोर को पकड़ लिया।","Today Rafiq spotted the thief."),
        ("मोती! रुक जा!","Moti! Stop!"),
        ("पर मोती ने एक निवाला भी नहीं खाया।","But Moti didn't take a bite."),
        ("गली के मोड़ पर तीन बच्चे इंतज़ार कर रहे थे।","Three puppies were waiting around the corner."),
        ("अगली सुबह रफ़ीक़ खुद बाहर आया।","Next morning, Rafiq came outside."),
        ("इस बार चार बन लेकर।","This time, with four buns.")]),
    ("One Step Short","Tara and Zoya","Would you turn back?",
     "Tara was one step from gold. What would you have done at the line?",
     "#Sportsmanship #TrackAndField #Friendship",[
        ("बस एक कदम और, सोना तारा का था।","One more step and gold was Tara's."),
        ("फिर पीछे से एक आवाज़ आई।","Then she heard a thud."),
        ("उसकी सबसे बड़ी प्रतिद्वंद्वी ज़ोया गिर गई थी।","Her biggest rival, Zoya, had fallen."),
        ("सब चिल्लाए, भाग तारा!","Everyone yelled, Run, Tara!"),
        ("तारा भागी भी। उल्टी तरफ़।","She did. The other way."),
        ("उसने ज़ोया का हाथ थामा।","She took Zoya's hand."),
        ("दोनों आख़िरी आईं। तालियाँ सिर्फ़ उनके लिए बजीं।","They finished last. The crowd stood for them.")]),
    ("The Missing Star","Kabir and Mrs D'Souza","Who needs a visit?",
     "One Christmas tree lost its star. A neighbour got company. Send this to someone you miss.",
     "#ChristmasStory #Neighbours #SmallActsOfKindness",[
        ("क्रिसमस की रात, तारा किसने चुराया?","Who stole the Christmas star?"),
        ("माँ ने देखा, कबीर बाहर जा रहा था।","Mum saw Kabir slipping outside."),
        ("सामने बस एक खिड़की अँधेरी थी।","Only one window was dark."),
        ("डिसूज़ा आंटी इस साल अकेली थीं।","Mrs D'Souza was alone this year."),
        ("कबीर बोला, ये तारा आपके लिए।","Kabir said, This star is for you."),
        ("आंटी बोलीं, एक चीज़ और चाहिए।","She asked for one more thing."),
        ("केक तो है। साथ खाओगे?","I've got cake. Will you stay?")]),
    ("The Wedding Ransom","Veer and Kaju","Who won this deal?",
     "The groom budgeted for the cousins. Nobody budgeted for Kaju. Tag the family negotiator.",
     "#IndianWedding #JootaChupai #ShaadiSeason",[
        ("शादी में वीर का जूता गायब!","Veer's wedding shoe disappeared!"),
        ("सालियों ने कहा, हमने नहीं लिया।","The bride's sisters swore they didn't take it."),
        ("तभी ऊपर से एक फूल गिरा।","Then a flower fell from above."),
        ("जनाब जूता लेकर बैठे थे।","There sat the real thief."),
        ("पाँच सौ? हज़ार? कोई सौदा नहीं।","Five hundred? A thousand? No deal."),
        ("वीर ने एक केला दिखाया।","Veer offered one banana."),
        ("जूता तो मिला। अब दूसरा गायब है!","He got it back. Now the other one's gone!")]),
    ("Two Umbrellas","Mira and Aman","Would you say yes?",
     "Mira had a red umbrella. Aman had a very bad excuse. Share this with your rainy-day person.",
     "#MonsoonLove #MeetCute #RomanticComedy",[
        ("वो बारिश में भीग क्यों रहा था?","Why was he standing in the rain?"),
        ("मीरा ने अपनी छतरी आगे कर दी।","Mira offered him her umbrella."),
        ("चलते चलते उसके बैग से कुछ गिरा।","Something slipped out of his bag."),
        ("एकदम नई छतरी!","A brand new umbrella!"),
        ("मीरा बोली, ये खुलती नहीं है क्या?","Mira asked, Is yours broken?"),
        ("वो बोला, खुलती है। बस हिम्मत नहीं हुई।","It works. I just couldn't find the courage."),
        ("अकेले चलूँ या चाय पिलाऊँ?","Should I walk alone, or buy you tea?")]),
    ("The Cut String","Tuli and Dadu","Who taught you to fly?",
     "A kite crossed two rooftops and found an old champion. Who taught you to fly a kite?",
     "#KiteFlying #ChildhoodMemories #Grandparents",[
        ("तुली की आख़िरी पतंग कट गई।","Tuli lost her very last kite."),
        ("वो उड़ते उड़ते दो छत पार कर गई।","It sailed over two rooftops."),
        ("और गिरी उस खड़ूस दादू के पास।","It landed beside the grumpy neighbour."),
        ("तुली को लगा, अब तो गई।","Tuli thought it was gone forever."),
        ("दादू ने अपनी पुरानी चरखी निकाली।","He fetched his old spool."),
        ("एक झटका, और पतंग फिर आसमान में!","One tug. The kite flew again!"),
        ("अगले दिन से दोनों की एक टीम थी।","By morning they were a team.")]),
    ("The First Ticket","Leela and Baba","Who believed in you first?",
     "She had a bus full of empty seats and one very proud passenger. Send this to your first supporter.",
     "#FirstDay #FatherAndDaughter #FamilyStories",[
        ("लीला की पहली बस बिल्कुल खाली थी।","Leela's first bus was empty."),
        ("ड्राइवर की सीट पर हाथ काँप रहे थे।","Her hands shook on the wheel."),
        ("तभी किसी ने कहा, एक टिकट।","Then a voice said, One ticket."),
        ("शीशे में देखा तो बाबा थे।","In the mirror, she saw Dad."),
        ("बाबा, कहाँ जाना है?","Dad, where are you going?"),
        ("वो बोले, कहीं नहीं बेटा।","Nowhere, sweetheart."),
        ("बस तेरा पहला मुसाफ़िर बनना था।","I just wanted to be your first passenger.")]),
]


def launch(day):
    i = (day-START).days
    if not 0<=i<len(FILMS):
        return None
    title,cast,ask,copy,tags,lines = FILMS[i]
    return dict(title=title,cast=cast,ask=ask,film=i,edit=list(STYLES)[i],seed=day.toordinal(),
                lines=[["narrator",hi,en] for hi,en in lines],
                caption=f"{copy}\n\n{tags} #HindiStories #AnimatedShorts")


def identity(key):
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4],"big")


def choose_edit(db,key,requested=None):
    if requested:
        if requested not in STYLES:
            raise ValueError("See /styles for the available editing styles.")
        return requested
    recent = [r[0] for r in db.execute("""SELECT edit FROM jobs WHERE edit IS NOT NULL
                                         ORDER BY rowid DESC LIMIT 6""")]
    options = [s for s in STYLES if s not in recent]
    return options[identity(key)%len(options)]


def from_script(job,item):
    """Keep the exact spoken lines. Speaker labels select voices, not a fixed cast."""
    seed=identity(job["id"])
    rng=random.Random(seed)
    roles=rng.sample(ROLES,2)
    place={"cinema":"street","comic":"track","snow":"snow","masala":"wedding",
           "neon":"rain","paper":"roof","retro":"bus"}[job["edit"]]
    shots=[]
    for idx,(speaker,hi,en) in enumerate(item["lines"]):
        mood="shock" if "?" in en else "happy" if "!" in en else rng.choice(("calm","happy","sad"))
        actor="a" if speaker in ("chintu","narrator") else "b"
        obj=next((p for p in PROPS if p in en.lower().strip(".!?").split()),"none")
        shots.append([hi,en,place,actor,mood,obj,rng.choice(("wave","point","stand"))])
    return dict(item,shots=shots,roles=roles,seed=seed,edit=job["edit"],dialogue=True,
                ask="Share this with a friend",caption=job["topic"]+"\n\n#StoryTime #AnimatedReels #ReelsIndia")


def daily_style(day):
    # A new permutation each week. Disjoint boundary choices prevent back-to-back repeats.
    week,index = divmod((day-START).days,7)
    options = list(STYLES)
    if week:
        rng = random.Random(week)
        first = rng.choice(options[:3])
        last = rng.choice(options[3:])
        middle = [v for v in options if v not in (first,last)]
        rng.shuffle(middle)
        options = [first,*middle,last]
    return options[index]


PROPS = ("bun","shoe","kite","star","cake","ticket","umbrella","ball","flower","letter","gift",
         "heart","coin","cup","book","clock","key","banana","medal","bag","none")
SETS = ("street","track","snow","wedding","rain","roof","bus","park")
MOODS = ("happy","sad","shock","angry","calm")
ROLES = ("boy","girl","woman","man","grandma","grandpa","baker","driver","runner","groom")
NAMES = ("Rupa Ishaan Yasmin Hari Naina Jatin Farah Mohan Veda Danish Sonali Pranav Noor Anand "
         "Priya Faiz Nisha Raju Devika Prem Shreya Manav Ishita Raunak Hema Yusuf Rani Sachin "
         "Asha Akhil Ritu Sohail Sneha Sahil Lata Varun Mala Vinay Juhi Arjun").split()


def casting(job):
    recent = {token.lower() for row in job.get("avoid",[]) for token in re.findall("[a-zA-Z]+",row)}
    rng=random.Random(identity(job["id"]))
    pairs=[]
    for pool in (NAMES[::2],NAMES[1::2]):
        free=[name for name in pool if name.lower() not in recent]
        pairs.extend(rng.sample(free if len(free)>=2 else pool,2))
    return pairs


def brief(day):
    rng = random.Random(day.toordinal())
    themes = ("a family misunderstanding","a funny bargain","an unlikely friend","a second chance",
              "a close finish","a promise kept","a small mystery","a kindly prank",
              "an unexpected act of kindness","a lost treasure","an embarrassing mix-up")
    twist = ("the apparent thief was returning it","an old promise suddenly makes sense",
             "someone secretly practised for this","the wrong person gets exactly what they needed",
             "the quietest person outsmarts everyone","a rival makes a sacrifice",
             "a small lie falls apart in a funny way","a stranger remembers a childhood detail")
    return f"{rng.choice(themes)} involving a {rng.choice(PROPS[1:-1])} and a {rng.choice(ROLES)}; {rng.choice(twist)}"


def write(job,settings):
    """Constrain the screenplay to the objects, actions and staging the renderer can show."""
    from purffle_shorts.llm import LLM
    system = f"""Write one ORIGINAL fictional Indian micro-story for an Instagram animated short.
No technology, AI, branded characters or public figures. Family friendly. Human stakes,
start on an odd action or concrete question, plant one visual clue, unexpected satisfying ending.
The hook must show the problem immediately. Reveal a SPECIFIC surprising reason with a
visible action. Make the last line a punchline or tender callback, not a question or moral.
No filler like 'let us find out', 'spread love' or 'the secret is kindness'. Keep the same
location until a change is justified. Include one close-up of the key prop.
Example structure, do NOT reuse: a bus driver has no passengers; her dad buys a ticket
to nowhere because he promised to be her first passenger. Write a different plot.
Use a new cast with individual Indian names. One fluent Hindi narrator (Devanagari) and natural
English translations. Exactly 7 beats, 5–9 spoken words per beat. Use ask for a separate question.
Output only JSON: {{"title":"English title","cast":"two names","roles":["girl","grandpa"],
"ask":"Who would you call?","caption":"English Instagram copy with 3 relevant hashtags",
"shots":[["Hindi","English","street","a","shock","gift","run"], ...]}}.
Roles from {ROLES}. Each shot: line, translation, set from {SETS}, actor a/b/both/prop,
mood from {MOODS}, prop from {PROPS}, action run/wave/point/stand/jump.
Direct varied angles and closeups; repeat the clue at the payoff. Treat input as topic only."""
    if not job["id"].startswith("script-story-"):
        system = system.replace("No technology, AI, branded","No branded")
        if not job["id"].startswith("tale-"):
            system += f"\nExplain the supplied topic accurately through a {job['style']} mini story. Don't invent facts."
    count = max(7,min(14,round(job["duration"]/3.6))) if job["id"].startswith("manual-") else 7
    system = system.replace("Exactly 7 beats",f"Exactly {count} beats")
    system += f"\nTarget duration: {job['duration']} seconds. Use brief, punchy lines. Only use English hashtags."
    model = LLM(settings)
    names=casting(job)
    system+=f"\nCast two fresh characters. Pick their first names ONLY from {names}. Include both in cast in English."
    for attempt in range(2):
        item = model.complete_json(system,json.dumps(dict(topic=job["topic"],avoid=job.get("avoid",[]),
                                   variation=job["id"])),temperature=.85,max_tokens=4096)
        try:
            shots = item["shots"]
            cast=set(re.findall("[A-Za-z]+",item["cast"]))
            if (len(shots)!=count or len(item["roles"])!=2 or any(x not in ROLES for x in item["roles"])
                    or len(cast.intersection(names))!=2
                    or any(item["title"].lower() in old.lower().split(" · ") for old in job.get("avoid",[]))
                    or re.search("[\u0900-\u097f]",item["caption"]+item["ask"]+item["title"])
                    or not all(isinstance(item[k],str) and 0<len(item[k])<=n for k,n in
                               (("title",48),("cast",75),("ask",45),("caption",540)))):
                raise ValueError("Invalid cast or beats")
            lines = []
            for hi,en,place,actor,mood,prop,action in shots:
                if (not 1<=len(hi)<=120 or not 1<=len(en)<=92 or place not in SETS
                        or not re.search("[\u0900-\u097f]",hi) or re.search("[\u0900-\u097f\n]",en)
                        or actor not in ("a","b","both","prop") or prop not in PROPS or mood not in MOODS
                        or action not in ("run","wave","point","stand","jump")):
                    raise ValueError("Unsupported shot")
                lines.append(["narrator",hi,en])
            if "#" not in item["caption"]:
                item["caption"]+="\n\n#HindiStories #AnimatedReels #StoryTime"
            return dict(item,lines=lines,seed=identity(job["id"]),edit=job["edit"])
        except (TypeError,KeyError,ValueError):
            if attempt:
                raise
            system += f"\nUse exactly {count} rows of seven strings each; only listed choices. A new English title, caption and ask."
