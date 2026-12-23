"""Parse a screenplay without sending directions, casting or speaker names to TTS."""
import re


ALIASES = {
    "Iron Man": ("Tony Stark","Tony","Ironman","Anthony Stark","Stark","टोनी स्टार्क","टोनी","आयरन मैन"),
    "Doctor Doom": ("Dr Doom","Dr. Doom","Doom","Victor von Doom","Victor","डॉक्टर डूम","डूम"),
    "Spider-Man": ("Spiderman","Spider Man","Peter Parker","Peter","Spidey","पीटर पार्कर","पीटर","स्पाइडर मैन"),
    "Thor": ("Thor Odinson","थॉर","थोर"),
    "Loki": ("Loki Laufeyson","लोकी"),
    "Captain America": ("Steve Rogers","Steve","कैप्टन अमेरिका","स्टीव रोजर्स"),
    "Scarlet Witch": ("Wanda Maximoff","Wanda","वांडा","स्कारलेट विच"),
    "Doctor Strange": ("Stephen Strange","Dr Strange","Dr. Strange","डॉक्टर स्ट्रेंज"),
    "Wolverine": ("Logan","वुल्वरिन"),
    "Deadpool": ("Wade Wilson","डेडपूल"),
    "Thanos": ("थानोस","थैनोस"),
    "Hulk": ("Bruce Banner","Banner","हल्क"),
    "Black Panther": ("T'Challa","Black Panther","ब्लैक पैंथर"),
    "Black Widow": ("Natasha Romanoff","Natasha","ब्लैक विडो"),
    "Hawkeye": ("Clint Barton",), "Captain Marvel": ("Carol Danvers",),
    "Ant-Man": ("Ant Man","Scott Lang"), "Star-Lord": ("Star Lord","Peter Quill"),
    "Groot": (), "Rocket Raccoon": (), "Gamora": (), "Ultron": (), "Nick Fury": (),
    "Magneto": ("Erik Lehnsherr",), "Daredevil": ("Matt Murdock",), "Venom": ("Eddie Brock",),
    "War Machine": ("James Rhodes","Rhodey"), "Falcon": ("Sam Wilson",),
    "Winter Soldier": ("Bucky Barnes","Bucky"), "Miles Morales": ("Miles",),
    "Vision": (), "Silver Surfer": (), "Galactus": (), "Kang": ("Kang the Conqueror",),
    "Mr Fantastic": ("Reed Richards","Mister Fantastic"), "Invisible Woman": ("Sue Storm",),
    "Human Torch": ("Johnny Storm",), "The Thing": ("Ben Grimm",),
}
LOOKUP = {a.casefold():name for name,aliases in ALIASES.items() for a in (name,*aliases)}
KNOWN = re.compile(r"(?<![\w\u0900-\u097f])(?:"+"|".join(map(re.escape,sorted(LOOKUP,key=len,reverse=True)))+
                   r")(?![\w\u0900-\u097f])",re.I)
LEGACY = {"chintu","teacher","bot","narrator"}
ROLES = {
    "wizard": ("mage", "magician", "sorcerer", "warlock", "जादूगर"),
    "knight": ("paladin", "योद्धा"), "warrior": ("fighter",),
    "robot": ("android", "automaton", "रोबोट"), "astronaut": ("cosmonaut",),
    "pilot": ("aviator", "पायलट"), "engineer": ("mechanic", "इंजीनियर"),
    "scientist": ("inventor", "वैज्ञानिक"), "teacher": ("professor", "शिक्षक"),
    "pirate": ("buccaneer",), "witch": ("sorceress",), "fairy": ("pixie",),
    "king": ("राजा",), "queen": ("रानी",), "princess": ("राजकुमारी",),
    "dragon": ("ड्रैगन",), "fox": ("लोमड़ी",), "rabbit": ("bunny", "खरगोश"),
    "cat": ("kitten", "बिल्ली"), "dog": ("puppy", "कुत्ता"), "owl": ("उल्लू",),
    "detective": ("sleuth",), "chef": ("cook",), "farmer": ("किसान",),
}
ROLE_PATTERN="|".join(re.escape(term) for role,aliases in ROLES.items() for term in (role,*aliases))
INTRO=re.compile(rf"\b(?P<desc>(?i:(?:(?:blue|red|amber|silver|white|black|green|golden|violet) )?"
                 rf"(?:{ROLE_PATTERN})))\b,?[ \t]+(?:named |called )?(?P<name>[A-Z][a-z]{{1,24}})\b")
VISUAL = r"camera|action|position(?:ing|s)?|background|location|setting|lighting|shot|visuals?|music|sfx|vfx|environment|transition|characters|effects|cut to"
STAMP = r"(?:\d{1,2}:)?\d{1,2}(?:\.\d+)?s?"
CUE = re.compile(rf"^[\[(]?\s*({STAMP})(?:\s*[-–—]\s*({STAMP}))?\s*(?:[\])]\s*|:\s+|\s+|$)",re.I)
SPEECH = re.compile(r"^([\w\u0900-\u097f][\w\u0900-\u097f .’'‑-]{0,45}?)(?:\s*(?:\(([^)]+)\)|(?:->|→)\s*([^:]+)))?\s*:\s*(.*)$")
LOCATIONS = {
    "hq": r"\b(?:hq|headquarters|command center|command deck|avengers tower|base)\b|मुख्यालय",
    "lab": r"\b(?:lab|laboratory|reactor|workshop|experiment)\b|प्रयोगशाला|लैब",
    "ruins": r"(?:ruined|destroyed|fallen|shattered|burning) city|ruins|rubble|खंडहर|तबाह",
    "battleworld": r"battle\s?world|बैटलवर्ल्ड",
    "cosmos": r"cosmic|battlefield|galaxy|outer space|orbit|planet|moon|अंतरिक्ष|ब्रह्मांड",
    "portal": r"portal|magic|rift|dimension|पोर्टल|जादू",
    "park": r"\bpark\b|garden|बगीचा", "track": r"\btrack\b|stadium|race",
    "roof": r"rooftop|terrace|छत", "snow": r"snowfall|snowy|बर्फ",
}
CAMERAS = {"shoulder":r"over.the.shoulder|\bots\b|shoulder shot","reaction":r"reaction",
           "close":r"close[ -]?up|push in|zoom in","wide":r"\bwide\b|establish|pull back",
           "duel":r"confront|face.off|duel|standoff","two":r"two.shot|medium"}


def canonical(name):
    name=" ".join(name.replace("‑","-").split()).strip(" .*")
    alias=re.fullmatch(r"(.+?)\s*\(([^)]+)\)",name)
    if alias and alias[1].casefold() in LOOKUP:
        name=alias[1]
    if name.casefold() in LEGACY:
        return name.casefold()
    return LOOKUP.get(name.casefold(),name)


def names(text):
    text=re.sub(r"\bSteve Jobs\b"," ",text.replace("‑","-"),flags=re.I)
    return list(dict.fromkeys(canonical(m[0]) for m in KNOWN.finditer(text)
                              if m[0] not in ("vision","banner","stark","falcon","venom","miles","doom")
                              and (m[0].lower()!="the thing" or m[0]=="The Thing")))


def marvel(text):
    return bool(names(text) or re.search(r"\b(?:marvel|avengers?|mcu|battleworld|x-men|multiverse saga|"
                                         r"doomsday|secret wars|wakanda|asgard|fantastic four)\b|मार्वल|एवेंजर्स",text,re.I))


def marvel_job(job):
    if not job["id"].startswith(("script-","manual-","tale-","draft-")):
        return False
    if job["id"].startswith(("script-inside-","script-hour-","script-story-")):
        return False
    text=job["topic"] or ""
    if job["script"]:
        import json
        text+=" "+json.dumps(json.loads(job["script"]),ensure_ascii=False)
    return marvel(text)


def seconds(value):
    bits=value.lower().rstrip("s").split(":")
    return float(bits[-1])+(60*int(bits[0]) if len(bits)==2 else 0)


def match(options,text):
    return next((k for k,pattern in options.items() if re.search(pattern,text,re.I)),None)


def parse(body,title,duration=30):
    cast,lines,directions,addresses={},[],[],[]
    section="plain"
    directed=bool(re.search(r"\[(?:CAST|SCENE|VISUAL|DIALOGUE|SCRIPT)",body,re.I))
    pending=None
    until=None
    def actor(name,description=""):
        name=canonical(name)
        if not name or len(name)>46:
            raise ValueError("Keep actor names between 1 and 46 characters.")
        key=next((k for k in cast if k.casefold()==name.casefold()),name)
        if key!="narrator" or re.search(r"\b(visible|on.screen|show)\b",description,re.I) and not re.search(r"hidden|invisible|off.screen|not visible",description,re.I):
            if description or key not in cast:
                cast[key]=description
        return key

    def direction(text):
        if text:
            directions.append(dict(at=pending,end=until,line=len(lines),text=text))

    for raw in body.splitlines():
        row=raw.strip().lstrip("•* ").strip()
        if not row or row.startswith(("//","#")):
            continue
        row=re.sub(r"^[-–]\s+","",row)
        marker=re.match(r"^\[(/?)(CAST|SCENES?|DIALOGUE|SCRIPT|AUDIO|SPEECH|VISUALS?)(?:\s+([^\]]+))?\]\s*:?\s*(.*)$",row,re.I)
        if marker:
            close,kind,extra,row=marker.groups()
            section=("dialogue" if close else "cast" if kind.lower()=="cast" else
                     "scene" if kind.lower().startswith(("scene","visual")) else "dialogue")
            pending=until=None
            if extra and not extra.isdigit():
                row=extra+" "+row
            if not row.strip():
                continue
        if section=="cast":
            pair=re.split(r"\s*(?::|=|[–—]|\s-\s)\s*",row,maxsplit=1)
            if len(pair)==1:
                for name in row.split(","):
                    actor(name)
            else:
                actor(*pair)
            continue
        cue=CUE.match(row) if re.match(r"^\[|^\(?\d{1,2}[:s–-]",row) else None
        if cue:
            pending=seconds(cue[1])
            until=seconds(cue[2]) if cue[2] else None
            if pending>=duration or until is not None and not pending<until<=duration:
                raise ValueError(f"Scene cues must fit within {duration}s.")
            row=row[cue.end():].strip(" \t—–-:")
            if not row:
                continue
        if re.match(rf"^(?:{VISUAL}|scene(?:\s+\d+)?)\s*[:=]",row,re.I):
            direction(row)
            continue
        if row.startswith(("[","(")):
            direction(row.strip("[]() "))
            continue
        label=SPEECH.match(row)
        if section=="scene" and label and re.match(r"(?:stands?|standing|positioned|on the|left|right|cent(?:er|re)|facing|looks? at|walking|sitting|enters?|points?|wearing)\b",label[4],re.I):
            actor(label[1])
            direction(label[1]+" "+label[4])
            continue
        if not label and (section=="scene" or cue or directed):
            direction(row)
            continue
        target=None
        if label:
            name,note,direct,row=label.groups()
            role=actor(name)
            if direct or note and note.lower().startswith("to "):
                target=actor(direct or note[3:])
            elif note:
                direction(role+" "+note)
            section="dialogue"
        else:
            role="narrator"
        for note in re.findall(r"\[([^]]+)\]|\(([^)]+)\)",row):
            direction(role+" "+"".join(note))
        row=re.sub(r"\[[^]]+\]|\([^)]+\)","",row).strip()
        if not row:
            continue
        spoken,sep,sub=row.partition("|")
        spoken=spoken.strip()
        if not re.search(r"[a-zA-Z0-9\u0900-\u097f]",spoken) or any(len(w)>38 for w in spoken.split()):
            raise ValueError("Use spoken words, without long links.")
        if sep and (not re.search("[A-Za-z0-9]",sub) or re.search("[\u0900-\u097f]",sub) or len(sub)>120):
            raise ValueError("Use a short English translation after |.")
        lines.append([role,spoken,sub.strip() if sep else None])
        addresses.append(target)
        pending=until=None
    limit=min(90,3*duration)
    if not lines or len(lines)>18 or sum(len(line[1].split()) for line in lines)>limit:
        raise ValueError(f"Use 1–18 dialogue lines, no more than {limit} spoken words.")

    context="\n".join([title,*[d["text"] for d in directions],*[r[1] for r in lines]])
    for name in names(context):
        actor(name)
    # Infer a role from direct introductions, without treating the rest of
    # the sentence as a character description or sending it to image search.
    for match_intro in INTRO.finditer(KNOWN.sub(" ",context)):
        name=match_intro["name"]
        if name not in ("The","Who","With","And","In","For","Of","From","To","At") and not cast.get(name):
            actor(name,match_intro["desc"])
    # New proper names in narration, direct address and blocking, even without a CAST entry.
    for text in [d["text"] for d in directions]+[r[1] for r in lines]+[r[2] for r in lines if r[2]]:
        masked=KNOWN.sub(" ",text)
        found=re.findall(r"(?<![-\w])([A-Z][a-z]{2,})\b(?=,|\s+(?:says|asks|shouts|replies|turns|runs|walks|enters|stands|nods|points|raises|whispers|opens|looks|arrives|appears|joins|calls|grabs|faces|on the left|on the right|left|right|center))",masked)
        found+=re.findall(r"\b(?:meets|met|called|named|with|greets|tells|rescues|saves|asks|faces|joins|Hello,|Hey,|and)\s+([A-Z][a-z]{2,})\b",masked)
        for name in found:
            if (match(LOCATIONS,name) or match(CAMERAS,name) or name in
                    ("Hello","Yes","Now","But","Wait","Look","Well","Listen","Please","Okay","Hey","Stop","No",
                     "Then","Finally","Suddenly","Camera","Wide","Left","Right","Center","Close","Action","Today",
                     "One","Two","Three","First","Here","There","Run","Quick","Help","What","Why","Come","Before","After","Narrator",
                     "Kid","Buddy","Friend","Sir","Mister","Miss","Dude","Guys","Everyone",
                     "Lightning","Energy","Night","Sparks","Zoom","India","Earth","The","Avengers","City")):
                continue
            if not any(name in k.split() for k in cast):
                actor(name)
        for name in re.findall(r"(?:^|\s)([\u0900-\u097f]+)\s+(?:बोला|बोली|चिल्लाया|चिल्लाई|पूछता|पूछती|कहता|कहती)(?=\s|[।,]|$)",masked):
            actor(name)
    if re.search(r"(?:show|visible|on.screen)\s+narrator|narrator\s+(?:visible|on.screen)",context,re.I):
        actor("narrator","visible")
    if len(cast)>12:
        raise ValueError("Use up to 12 on-screen characters per part.")
    for j,(role,spoken,sub) in enumerate(lines):
        mentioned=names(spoken)+[k for k in cast if re.search(r"(?<!\w)"+re.escape(k)+r"(?!\w)",spoken,re.I)]
        adjacent=[r[0] for r in lines[j+1:j+2]+lines[max(0,j-1):j]]
        addresses[j]=addresses[j] or next((k for k in mentioned+adjacent+list(cast) if k!=role and k in cast),None)
    return dict(lines=lines,cast=cast,directions=directions,addresses=addresses,
                place=match(LOCATIONS,context) or "hq",
                fan=bool(set(cast)&ALIASES.keys() or re.search(r"fan[ -]?(?:theor|made)|what if|marvel",context,re.I)))


class MissingCast(ValueError):
    pass


def missing_cast(item):
    return [name for name in item.get("cast",{}) if name in ALIASES]


def require_drawable(item):
    missing=missing_cast(item)
    if missing:
        raise MissingCast("Unavailable cast: "+", ".join(missing))


def hashtags(item):
    """Build a short text caption from the episode, independent of render availability."""
    title=item.get("title","")
    context="\n".join([title,*[r[1] for r in item["lines"]],
                       *[r[2] for r in item["lines"] if r[2]],
                       *[d["text"] for d in item.get("directions",[])]])
    characters=list(dict.fromkeys(names(title)+missing_cast(item)+names(context)))
    if not characters and not marvel(context):
        return "#AnimatedStories #StoryTime"+(" #FanTheory" if item.get("fan") else "")
    tags=[re.sub("[^A-Za-z0-9]","",name) for name in characters]
    for term,pattern in (("Battleworld",r"battle\s?world|बैटलवर्ल्ड"),("SecretWars",r"secret wars"),
                         ("Multiverse",r"multiverse|मल्टीवर्स"),("Avengers",r"avengers|एवेंजर्स"),
                         ("Asgard",r"asgard"),("Wakanda",r"wakanda")):
        if re.search(pattern,context,re.I):
            tags.append(term)
    return " ".join("#"+tag for tag in ["Marvel",*tags[:3],"FanTheory"])


def caption(topic,item):
    tags=hashtags(item)
    fan="Fan theory · Fictional conversation\n" if "#FanTheory" in tags else ""
    return fan+topic+"\n\n"+tags


def prepare(job,item):
    import stories
    require_drawable(item)
    seed=stories.identity(job["id"])
    return dict(item,seed=seed,edit=job["edit"],ensemble=True,
                caption=caption(job["topic"],item))


def upgrade(item):
    """Reparse unreviewed jobs from the earlier parser, which stored unknown labels as speech."""
    if "directions" in item:
        return item
    body=[]
    for role,text,sub in item["lines"]:
        prefix="" if role=="chintu" and SPEECH.match(text) else role+": "
        body.append(prefix+text+(" | "+sub if sub else ""))
    return dict(item,**parse("\n".join(body),item["title"]))
