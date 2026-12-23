"""Inside Out: 11:45 IST, everyday objects that turn motion into sound."""
from datetime import date, timedelta
import json
import re

START = date(2026, 12, 23)
AUTO = START + timedelta(days=7)
TITLE = "Inside Out"
SETS = ("Mountain veranda", "Cycle repair lane", "Christmas cabin", "Record shop",
        "Rooftop concert", "Piano studio", "Beach boardwalk")
OBJECTS = ("wind chimes", "striker bicycle bell", "glockenspiel", "vinyl turntable",
           "snare drum", "mechanical metronome", "acoustic guitar")
TITLES = ("The Silent Wind", "One Flick, Two Sounds", "The Christmas Code",
          "A Song in a Scratch?", "The Dancing Grains", "Race the Tick", "The Invisible Ruler")
HOOKS = (
    "The wind is still blowing. Why did the chimes go silent? Watch the little wooden disc.",
    "Why does a bike bell go quiet the instant you touch it? Listen for the short ring.",
    "Three bars. One Christmas tune. Can you name it before the last note?",
    "A needle takes one long spiral ride. What happens when the record spins too fast?",
    "Can you see a beat? Watch the grains on the drum when the sticks stop.",
    "Which way would you slide the weight to make the clicks faster?",
    "One string, two different notes. Can you hear the octave?",
)
TAGS = ("WindChimes", "BikeBell", "ChristmasMusic", "VinylRecords", "Drums", "Metronome", "Guitar")
FACTS = (
    "Four tubes vary in LENGTH, never thickness. A leaf pulls the cord and a flat wooden disc hits tubes. Long is lower. The disc is removed in shot 7 and returns in shot 8 with a rising run.",
    "Pulling a lever bends a spring. The small grey hammer strikes brass. A rubber pad damps the ringing in shots 7 and 8, leaving a click.",
    "Three metal bars: red is longest and lowest, green middle, yellow highest. Main vibration has two still points at mounting holes. Shot 7 plays a new pattern, not a named song.",
    "The spiral groove moves a needle. A cartridge converts motion to an electrical signal. Faster rotation raises both tempo and pitch in shot 7.",
    "Rice falls on a drumhead. It bounces when the vibrating head pushes it upward. A harder tap sends grains higher. Never imply that air alone lifts them.",
    "The lower weight stays fixed. Only the upper weight slides down, shortening the time between clicks. A gear advances with the swings.",
    "The open string is pressed at fret 12. The sounding length halves, pitch rises an octave. Shot 8 alternates the open and stopped notes.",
)

# One row per shot. Slash cuts are in the spoken Roman Hindi subtitles.
SCRIPTS = {
    0: """हवा अभी भी चल रही है। फिर संगीत क्यों रुक गया?|Hawa chal rahi hai. / *Sangeet* kyun ruka?|The wind is still blowing. Why did the music stop?
इन नलियों के बीच ये छोटी सी चकरी देखो।|Beech mein ye / *chakri* dekho.|Look at the little disc between the tubes.
नीचे लटके इस पत्ते को हवा धक्का देती है।|Hawa is *patte* ko / dhakka deti hai.|The wind pushes the leaf hanging below.
डोरी खिंचती है, और चकरी नली से टकराती है।|Dori khinchi, / *chakri takraayi!*|The cord swings and the disc strikes a tube.
लंबी नली की आवाज़ सुनो। अब छोटी वाली।|Pehle *lambi.* / Ab *chhoti.*|Listen to the long tube. Now the short one.
छोटी वाली का सुर ज़्यादा ऊँचा था, है ना?|Chhoti ka sur / *ooncha* tha na?|The shorter tube sounded higher, right?
अब चकरी निकाल देते हैं। पत्ता अभी भी हिल रहा है।|Ab *chakri hatao.* / Patta ab bhi / hil raha hai.|Take the disc away. The leaf is still moving.
पर नली को छुएगा कौन? चलो, वापस लगाते हैं।|Par bajayega *kaun?* / Waapas lagao!|But what will strike the tubes? Let's put it back!""",
    1: """घंटी को बस एक बार छुआ। दो आवाज़ें कैसे आईं?|Ek baar chhua. / *Do awaazein* kaise?|One flick. Why did the bell ring twice?
ढक्कन हटाओ, अंदर ये छोटा सा हथौड़ा देखो।|Dhakkan hatao. / Ye chhota sa *hathauda!*|Lift the dome. See the tiny hammer?
अंगूठे से लीवर खींचो, तो स्प्रिंग मुड़ती है।|Lever *kheencho,* / spring mudti hai.|Pull the lever and the spring bends.
छोड़ते ही हथौड़ा पीतल से टकराकर लौट आता है।|Chhodte hi / *peetal* pe chot, / phir waapas.|Let go. The hammer strikes the brass and springs back.
पहली आवाज़ उस टक्कर की थी।|Pehli awaaz / us *takkar* ki thi.|The first sound was the impact.
लेकिन उसके बाद भी ढक्कन काँपता रहता है। सुनो।|Par dhakkan ab bhi / *kaanp raha hai.* / Suno.|But the dome keeps vibrating. Listen.
अब किनारे पर रबर लगाते हैं। फिर बजाओ।|Ab kinaare pe / *rubber* lagao. / Phir bajao.|Now hold rubber against the rim and try again.
कंपन रुक गया। अब सिर्फ़ खट सुनाई दिया ना?|*Kampan* ruk gaya. / Sirf khat suna na?|The vibrations died away. Hear just the click?""",
    2: """सिर्फ़ तीन पट्टियों से क्रिसमस की धुन पहचान पाओगे?|Sirf *teen pattiyan.* / Dhun pehchaanoge?|Can you name the Christmas tune with just three bars?
पहले इस लंबी पट्टी पर चोट करते हैं।|Pehle ye / *lambi patti.*|First, strike this long bar.
ये बीच से झुकती है, फिर वापस उछलती है।|Beech se *jhukti hai,* / phir uchhalti hai.|It bends in the middle and springs back.
ये दोनों छेद यहाँ क्यों हैं, बिल्कुल सिरे पर क्यों नहीं?|Dono *chhed* yahan / kyun hain?|Why are the two holes here and not at the ends?
क्योंकि बजते वक़्त ये दो जगहें सबसे कम हिलती हैं।|Ye do jagah / *sabse kam* hilti hain.|These two points barely move in the main vibration.
अब छोटी पट्टी सुनो। इसका सुर ज़्यादा ऊँचा है।|Chhoti patti suno. / Sur *ooncha* hai.|Hear the shorter bar? Its note is higher.
अब बताओ, ये कौन सी धुन है?|Ab batao, / *kaun si dhun?*|Now name the tune.
पहले तीन सुरों में ही पहचान लिया था क्या?|Pehle *teen sur* / kaafi the kya?|Did you get it in the first three notes?""",
    3: """इस काली प्लेट में पूरा गाना कैसे छुप गया?|Is *kaali plate* mein / poora gaana kaise?|How did a whole song fit on this disc?
देखने में ये हज़ारों गोल घेरे लगते हैं।|Hazaaron *gol ghere* / dikh rahe hain?|Looks like thousands of separate circles.
लेकिन एक तरफ़ आम तौर पर एक ही लंबी नाली होती है।|Par ek taraf / *ek hi* lambi naali!|But each side usually has one long groove.
ये सुई उसी रास्ते पर अंदर की तरफ़ चलती है।|*Sui* isi raaste par / andar chalti hai.|The needle follows it inward.
नाली के छोटे छोटे मोड़ सुई को हिलाते हैं।|Chhote *mod* / sui ko hilaate hain.|Tiny wiggles in the groove move the needle.
कार्ट्रिज इस हरकत को बिजली के सिग्नल में बदलता है।|*Cartridge* banata hai / electrical signal.|The cartridge turns motion into an electrical signal.
अब प्लेट की रफ़्तार बढ़ाकर सुनो।|Ab *raftaar* badhao. / Suno!|Listen as we speed it up.
वही धुन तेज़ भी हुई और पतली भी। सुना?|Wahi dhun / *tez bhi, oonchi bhi!*|Same tune, faster AND higher. Hear it?""",
    4: """ये चावल बिना छुए नाचने वाले हैं। देखना।|Chawal *naachenge,* / bina chhue!|These grains are about to dance without a touch.
ढोल की खाल पर थोड़े से दाने रखो।|Dhol par rakho / *thode se daane.*|Place a few grains on the drumhead.
अब बीच में बस एक हल्की सी चोट।|Beech mein / *ek halki chot.*|Now just one light tap in the middle.
खाल पहले नीचे गई, फिर ऊपर उछली।|Pehle *neeche,* / phir oopar!|The skin dipped and bounced back.
उस धक्के ने दानों को हवा में उछाल दिया।|Us *dhakke* ne / daane uchhaale.|That push sent the grains flying.
अब ज़ोर से बजाते हैं। ऊँचाई पर नज़र रखना।|Ab *zor se!* / Oonchaai dekho.|Hit harder. Watch the height.
डंडी हट गई, फिर भी दाने क्यों हिल रहे हैं?|Dandi hat gayi. / *Phir bhi* hil rahe hain?|The stick is gone. Why are the grains still moving?
क्योंकि खाल अब भी काँप रही थी। फिर से देखो।|Khaal ab bhi / *kaanp rahi thi.*|The drumhead was still vibrating. Watch again!""",
    5: """इस टिक टिक से तेज़ ताली बजा सकते हो?|Is *tick tick* se / tez taali bajaoge?|Can you clap faster than this tick?
इसे कहते हैं मेट्रोनोम। ये ताल पकड़ना सिखाता है।|Ye hai *metronome.* / Taal pakdo.|A metronome helps you keep time.
नीचे एक भारी वज़न है, ऊपर एक छोटा।|Neeche *bhaari,* / oopar chhota.|There's a heavy weight below and a smaller one above.
हर झूले पर ये पहिया थोड़ा सा आगे बढ़ता है।|Har jhoole par / *pahiya* badhta hai.|The wheel advances a little on each swing.
अब ऊपर वाला वज़न नीचे खिसकाते हैं।|Ab *wazan* / neeche khiskao.|Now slide the upper weight down.
अनुमान लगाओ। टिक तेज़ होगी या धीमी?|*Tez* ya *dheemi?* / Socho.|Predict it. Faster or slower?
सुनो। अब उसी वक़्त में ज़्यादा टिक हैं।|Suno. Ab / *zyada tick* hain!|Listen. More ticks in the same time.
अब इसी के साथ ताली मिलाकर दिखाओ।|Ab *taali milao!*|Try clapping along now.""",
    6: """एक ही तार से दो अलग आवाज़ें निकालूँ?|*Ek taar,* / do awaazein?|Two different notes from one string?
पहले बिना दबाए ये तार सुनो।|Pehle bina dabaaye / *suno.*|Listen to the open string first.
ये यहाँ से वहाँ तक पूरा काँप रहा है।|Ye *poora taar* / kaanp raha hai.|The whole string is vibrating between these two points.
अब ठीक बीच में ये बारहवाँ फ्रेट देखो।|Beech mein / *baarahva fret* dekho.|See the twelfth fret, right in the middle?
इसके ठीक पीछे तार को दबा देते हैं।|Iske peeche / *taar dabao.*|Press the string just behind it.
अब सिर्फ़ आधा हिस्सा बजता है। सुनो।|Ab *aadha hissa* / bajta hai. Suno.|Now only half the length sounds. Listen.
लंबाई आधी, तो कंपन की रफ़्तार करीब दोगुनी।|Lambaai *aadhi,* / raftaar *doguni.*|Half the length gives about twice the frequency.
दोनों को बारी बारी सुनो। फ़र्क़ पकड़ पाए?|Baari baari suno. / *Fark* pakda?|Listen to both in turn. Hear the difference?""",
}


def episode(day):
    index = (day-START).days
    if index < 0:
        raise ValueError("Before launch")
    if index < 7:
        obj, scene = index, index
        title = TITLES[obj]
    else:
        obj, scene = index%7, (index+index//7)%7
        title = OBJECTS[obj].title()
    return dict(index=index, obj=obj, scene=scene, title=title,
                topic=f"{TITLE} {index+1} · {title}", setting=SETS[scene])


def write(day, settings=None, avoid=()):
    spec = episode(day)
    obj = spec["obj"]
    lines = [row.split("|") for row in SCRIPTS[obj].splitlines()]
    hook = HOOKS[obj]
    if day >= AUTO:
        from purffle_shorts.llm import LLM
        model = LLM(settings)
        prompt = """Write a new, accurate, playful Hindi micro-experiment for a short video.
The rig animates the same physical actions as the example, in that exact order.
Pick a fresh question, observation or listening challenge about this object, not a paraphrase.
Follow the provided facts exactly. Never change the physical properties, parts or the ending.
Use the given location and reveal the sound clue. No extra props or visible people.
Do not repeat earlier titles, hooks or questions. Eight shots, 6-10 Hindi words each.
Return JSON: {"title":"short English title","hook":"English Instagram question",
"lines":[["spoken Hindi in Devanagari","Roman Hindi / with *emphasis*","English translation"], ...]}.
Short subtitle phrases separated by /, no more than 22 characters each. No numbering."""
        for attempt in range(3):
            data = model.complete_json(prompt, json.dumps(dict(day=str(day), object=OBJECTS[obj],
                facts=FACTS[obj],setting=spec["setting"],example=lines, recent=list(avoid)),
                ensure_ascii=False), temperature=.72, max_tokens=3000)
            try:
                title, hook, rows = data["title"], data["hook"], data["lines"]
                if (not 3 <= len(title) <= 48 or not 10 <= len(hook) <= 290 or len(rows)!=8
                        or any(not isinstance(value,str) for row in rows for value in row)
                        or obj==0 and re.search(r"मोट[ीा]|पतल[ीा]|गेंद|thick|thin tube|ball\b",str(rows),re.I)
                        or any(title.casefold() in past.casefold() for past in avoid)
                        or re.search("[\u0900-\u097f]", title+hook)):
                    raise ValueError
                for hi, roman, en in rows:
                    if (not re.search("[\u0900-\u097f]", hi) or not 3 <= len(hi.split()) <= 14
                            or not 2 <= len(roman) <= 95 or not 3 <= len(en) <= 122
                            or re.search("[\u0900-\u097f\n]", roman+en)
                            or any(not p.strip() or len(p)>32 for p in roman.split("/"))):
                        raise ValueError
                lines = rows
                spec.update(title=title, topic=f"{TITLE} {spec['index']+1} · {title}")
                break
            except (KeyError, ValueError, TypeError):
                if attempt == 2:
                    raise ValueError("Invalid Inside Out script")
                prompt += "\nCheck title uniqueness, translations, eight rows and short Roman Hindi phrases."
    return dict(spec, lines=lines, caption=f"Inside Out #{spec['index']+1} · {spec['title']}\n{hook}"
                f"\n\n#HowItWorks #{TAGS[obj]} #SoundScience #HindiReels #Animation")
