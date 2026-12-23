"""The gold-and-ink Instagram tutorials. Only original episodes enter this feed."""
from datetime import datetime, timedelta
import json
import re
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
START = datetime(2026, 12, 23, 13, 30, tzinfo=IST)
HANDLE = "@techwithus2025"
PREFIX = "script-hour-"


def identity(slot):
    return PREFIX+slot.astimezone(IST).strftime("%Y%m%d-%H%M")


def index(slot):
    if slot < START or slot.astimezone(IST).minute != 30 or slot.second or slot.microsecond:
        raise ValueError("Invalid Creator Hour slot")
    return int((slot-START).total_seconds()//3600)


def film(title, headline, panel, contrast, action, caption, script):
    lines = [s.split("|") for s in script.splitlines()]
    return dict(title=title, headline=headline, panel=panel, contrast=contrast,
                action=action, caption=caption, lines=lines)


LAUNCH = [
    film("Stuck at 500 views?", ["TUMHARE VIEWS","500","PE ATKE?"],
         ["REEL VIEWS","500 - 1K","STUCK?"], ["GUESSWORK","STATUS"], ["CHECK","PEHLE STATUS","PHIR ACTION"],
         """Stuck at 500 views? Check Account Status before guessing why. Low views alone don't prove a restriction.

If a feature actually breaks, use Help → Report a problem. Try this template:
“On [date], I tried [steps] on [device]. I expected [result], but saw [error]. Screenshot attached.”

Save this for the next time something breaks.

#InstagramTips #AccountStatus #ReelsIndia #CreatorTips""",
         """पाँच सौ व्यूज़ पर अटक गए? पहले ये एक चीज़ देखो।|500 views par atak gaye? Pehle ye ek cheez dekho.
पाँच सौ से हज़ार व्यूज़ आना, अपने आप में किसी रोक का सबूत नहीं है।|500 se 1000 views aana, apne aap mein kisi rok ka saboot nahi hai.
ये चेक सेव कर लो।|Ye check save kar lo.
अंदाज़ा लगाने की जगह अपना अकाउंट स्टेटस देखो।|Andaaza lagane ki jagah apna Account Status dekho.
इंस्टाग्राम खोलो और नीचे अपनी प्रोफ़ाइल पर जाओ।|Instagram kholo aur neeche apni profile par jao.|INSTAGRAM KHOLO|PROFILE PAR JAO|feed
ऊपर दाईं तरफ़ तीन लाइनों पर टैप करो।|Upar daayin taraf teen lines par tap karo.|TOP RIGHT MEIN|TEEN LINES|profile
नीचे जाकर अकाउंट स्टेटस खोलो।|Neeche jaakar Account Status kholo.|NEECHE JA KAR|ACCOUNT STATUS|status
यहाँ कोई पाबंदी दिखे, तो उसकी वजह पढ़ो।|Yahan koi pabandi dikhe, toh uski wajah padho.|DETAILS KHOLO|WAJAH PADHO|checks
अगर कोई फ़ीचर सच में काम नहीं कर रहा, तभी हेल्प से रिपोर्ट करो।|Agar koi feature sach mein kaam nahi kar raha, tabhi Help se report karo.
रिपोर्ट में क्या लिखना है? नीचे कैप्शन में पूरा नमूना है।|Report mein kya likhna hai? Neeche caption mein poora namoona hai."""),
    film("Views are not people", ["EK REEL","1,000","VIEWS"],["ACCOUNTS REACHED","620","KYUN?"],["VIEWS","REACH"],["380","EXTRA VIEWS","SAMJHE?"],
         """1,000 views and 620 accounts reached can both be right. Views can include replays, while reach counts unique accounts. The example has 380 more views than accounts, not necessarily 380 people watching twice.

Compare both on your next Reel. Insights are available on professional accounts.

#ReelInsights #CreatorTips #InstagramGrowth #HindiReels""",
         """एक हज़ार व्यूज़ मतलब एक हज़ार लोग? ज़रूरी नहीं।|1000 views matlab 1000 log? Zaroori nahi.
मान लो व्यूज़ हज़ार हैं, पर रीच सिर्फ़ छह सौ बीस।|Maan lo views 1000 hain, par reach sirf 620.
इन दोनों का फ़र्क़ सेव कर लो।|In dono ka fark save kar lo.
व्यूज़ में रीप्ले भी आ सकते हैं। रीच अलग अलग अकाउंट गिनती है।|Views mein replay bhi aa sakte hain. Reach alag alag account ginti hai.
अपने प्रोफ़ेशनल अकाउंट की प्रोफ़ाइल खोलो।|Apne professional account ki profile kholo.|PROFESSIONAL ACCOUNT|PROFILE KHOLO|feed
अब अपनी कोई एक रील चुनो।|Ab apni koi ek Reel chuno.|APNI PROFILE SE|EK REEL CHUNO|grid
रील के नीचे व्यू इनसाइट्स पर टैप करो।|Reel ke neeche View Insights par tap karo.|NEECHE TAP KARO|VIEW INSIGHTS|reel
यहाँ व्यूज़ और अकाउंट्स रीच्ड देखो।|Yahan Views aur Accounts reached dekho.|COMPARE KARO|VIEWS AUR REACH|reach
फ़र्क़ तीन सौ अस्सी का है। इसका मतलब तीन सौ अस्सी लोगों ने दोबारा देखा, ऐसा नहीं।|Fark 380 ka hai. Iska matlab 380 logon ne dobara dekha, aisa nahi.
तुम्हारी रील पर कितना फ़र्क़ है? अभी चेक करो।|Tumhari Reel par kitna fark hai? Abhi check karo."""),
    film("One clean upload",["REEL KYUN","BLUR","HO GAYI?"],["BEFORE YOU POST","1080p","CHECK"],["FILTER","UPLOAD"],["HD","EK BAAR","CHECK KARO"],
         """Sharp in your gallery, soft after uploading? Try the highest-quality upload option under Media quality, if available. Start with a clean export, not a forwarded copy. A higher-quality upload can take longer and Instagram may still compress it.

#InstagramTips #ReelsEditing #VideoQuality #CreatorTips""",
         """गैलरी में वीडियो साफ़, लेकिन इंस्टाग्राम पर धुंधला? ये देखो।|Gallery mein video saaf, lekin Instagram par dhundhla? Ye dekho.
पहले अपनी असली फ़ाइल देखो। क्या वो भी धुंधली है?|Pehle apni asli file dekho. Kya wo bhi dhundhli hai?
अगली रील से पहले ये सेव कर लो।|Agli Reel se pehle ye save kar lo.
फ़िल्टर लगाने से पहले अपलोड की सेटिंग चेक करो।|Filter lagane se pehle upload ki setting check karo.
इंस्टाग्राम में अपनी प्रोफ़ाइल पर जाओ।|Instagram mein apni profile par jao.|INSTAGRAM KHOLO|PROFILE PAR JAO|feed
ऊपर तीन लाइनों वाला मेन्यू खोलो।|Upar teen lines wala menu kholo.|TOP RIGHT MEIN|MENU KHOLO|profile
अब मीडिया क्वालिटी ढूँढो।|Ab Media quality dhoondho.|SETTINGS MEIN|MEDIA QUALITY|quality
अगर ये विकल्प दिखे, तो हाईएस्ट क्वालिटी वाला स्विच चालू करो।|Agar ye option dikhe toh highest quality wala switch chalu karo.|YE OPTION DIKHE TOH|SWITCH ON KARO|toggle
अपलोड में थोड़ा ज़्यादा वक़्त लग सकता है। फिर भी कम्प्रेशन हो सकता है।|Upload mein thoda zyada waqt lag sakta hai. Phir bhi compression ho sakta hai.
फ़ॉरवर्ड की हुई कॉपी छोड़ो। सीधे असली फ़ाइल से पोस्ट करो।|Forward ki hui copy chhodo. Seedhe asli file se post karo."""),
    film("Find that saved Reel",["SAVED REELS","100+","KIDHAR?"],["YOUR SAVED POSTS","100+","LOST?"],["SCROLL","SORT"],["SAVED","EK NAAM","EK FOLDER"],
         """Stop scrolling through a hundred saved posts. Long-press the bookmark on a useful post and put it in a named collection. Try Hooks, Recipes or Places. Find it under your profile menu → Saved.

#InstagramTips #SavedPosts #CreatorTools #HindiReels""",
         """सौ रील्स सेव कीं, लेकिन ज़रूरत वाली एक भी नहीं मिलती?|100 Reels save ki, lekin zaroorat wali ek bhi nahi milti?
जब हर चीज़ एक ही जगह रखोगे, तो ढूँढोगे कैसे?|Jab har cheez ek hi jagah rakhoge, toh dhoondhoge kaise?
चलो इसी पोस्ट से शुरू करते हैं।|Chalo isi post se shuru karte hain.
बार बार स्क्रॉल मत करो। एक कलेक्शन बनाओ।|Baar baar scroll mat karo. Ek collection banao.
अपनी फ़ीड में कोई काम की पोस्ट खोलो।|Apni feed mein koi kaam ki post kholo.|FEED MEIN|POST KHOLO|post
पोस्ट के नीचे बुकमार्क को दबाकर रखो।|Post ke neeche bookmark ko daba kar rakho.|BOOKMARK KO|HOLD KARO|bookmark
प्लस दबाकर नया कलेक्शन बनाओ।|Plus daba kar naya collection banao.|PLUS PAR TAP KARO|NEW COLLECTION|collections
नाम ऐसा रखो जो बाद में भी याद रहे। जैसे, हुक्स।|Naam aisa rakho jo baad mein bhi yaad rahe. Jaise Hooks.|NAAM LIKHO|HOOKS|name
अब प्रोफ़ाइल का मेन्यू खोलो और सेव्ड में जाओ।|Ab profile ka menu kholo aur Saved mein jao.
वहाँ पूरा कलेक्शन मिलेगा। तुम्हारे पहले फ़ोल्डर का नाम क्या होगा?|Wahan poora collection milega. Tumhare pehle folder ka naam kya hoga?"""),
]


# Each row is a worked example, not a claim about the user's actual account.
# The four worksheet entries appear on the phone as the narrator reads them.
LESSONS = [
    ("Cut the intro", "INTRO", "RESULT",
     "क्या लोग तुम्हारा इंट्रो खत्म होने से पहले निकल जाते हैं?|Kya log tumhara intro khatam hone se pehle nikal jaate hain?",
     "फोटो एडिट सिखानी है? शुरू में अपना नाम बताना छोड़ो।|Photo edit sikhani hai? Shuru mein apna naam batana chhodo.",
     "पहले फाइनल फोटो दिखाओ।|Pehle final photo dikhao.|Final photo",
     "फिर उसी फोटो का पुराना वर्ज़न दिखाओ।|Phir usi photo ka purana version dikhao.|Original photo",
     "दोनों में सबसे बड़ा फर्क बताओ, जैसे रोशनी।|Dono mein sabse bada fark batao, jaise roshni.|Fix the light",
     "अब सीधे वही स्लाइडर हिलाकर दिखाओ।|Ab seedhe wahi slider hila kar dikhao.|Move one slider",
     "पहले बदलाव दिखा, फिर उसका तरीका। इंट्रो की ज़रूरत ही नहीं पड़ी।|Pehle badlaav dikha, phir uska tareeka. Intro ki zaroorat hi nahi padi.",
     "Skip the introduction in a photo tutorial. Show the finished edit, the original, the difference in lighting, then the slider that made it happen."),
    ("The mute test", "AUDIO", "TEXT",
     "क्या तुम्हारी रील बिना आवाज़ के भी समझ आती है?|Kya tumhari Reel bina awaaz ke bhi samajh aati hai?",
     "मेट्रो में बिना ईयरफ़ोन के लोग क्या देखेंगे? चलो आज़माते हैं।|Metro mein bina earphones ke log kya dekhenge? Chalo aazmaate hain.",
     "पोस्ट करने से पहले फ़ोन की आवाज़ बंद करो।|Post karne se pehle phone ki awaaz band karo.|Mute your phone",
     "पहले फ़्रेम से काम का पता चलना चाहिए।|Pehle frame se kaam ka pata chalna chahiye.|Show the task",
     "हर ज़रूरी स्टेप पर छोटा सा टेक्स्ट लिखो।|Har zaroori step par chhota sa text likho.|Label each step",
     "एक दोस्त से पूछो, उसने क्या सीखा?|Ek dost se poochho, usne kya seekha?|Ask a friend",
     "जहाँ दोस्त अटका, वहीं कैप्शन सुधारो। पूरी रील बदलने की ज़रूरत नहीं।|Jahan dost atka, wahin caption sudhaaro. Poori Reel badalne ki zaroorat nahi.",
     "Watch the draft on mute. Can a friend explain the steps without hearing you? Fix the first caption where they got lost."),
    ("A bio in three lines", "TITLE", "VALUE",
     "प्रोफ़ाइल देखी, फिर भी समझ नहीं आया कि तुम क्या करते हो?|Profile dekhi, phir bhi samajh nahi aaya ki tum kya karte ho?",
     "सिर्फ़ क्रिएटर लिखने से किसी को फ़ायदा कैसे पता चलेगा?|Sirf creator likhne se kisi ko fayda kaise pata chalega?",
     "सोचो तुम्हारे वीडियो किसके लिए हैं। जैसे, स्टूडेंट्स।|Socho tumhare video kiske liye hain. Jaise students.|For students",
     "पहली लाइन में लिखो, सस्ते लंच के आइडिया।|Pehli line mein likho, saste lunch ke ideas.|Budget lunches",
     "दूसरी में बताओ, सिर्फ़ दस मिनट लगेंगे।|Doosri mein batao, sirf dus minute lagenge.|In ten minutes",
     "तीसरी में अपनी सबसे आसान रेसिपी का रास्ता दिखाओ।|Teesri mein apni sabse aasaan recipe ka raasta dikhao.|Start: pinned recipe",
     "दस मिनट का वादा तभी करना, जब सच में उतना ही वक़्त लगे।|Dus minute ka vaada tabhi karna, jab sach mein utna hi waqt lage.",
     "Try a bio with a reader, a benefit and a starting point. Example: Budget lunches for students. Ready in ten minutes. Start with my pinned recipe. Only promise what you can deliver."),
    ("Which post was saved more?", "TOTAL", "RATE",
     "बीस सेव बेहतर हैं या पंद्रह? जवाब इतना सीधा नहीं है।|20 saves behtar hain ya 15? Jawaab itna seedha nahi hai.",
     "दो रील्स की रीच अलग हो, तो सिर्फ़ सेव गिनना अधूरी कहानी है।|Do Reels ki reach alag ho toh sirf saves ginna adhoori kahani hai.",
     "पहली रील, एक हज़ार अकाउंट और बीस सेव।|Pehli Reel, 1000 accounts aur 20 saves.|A: 20 / 1000",
     "यानी हर सौ अकाउंट पर दो सेव।|Yaani har 100 accounts par 2 saves.|A: 2 per 100",
     "दूसरी रील, पाँच सौ अकाउंट और पंद्रह सेव।|Doosri Reel, 500 accounts aur 15 saves.|B: 15 / 500",
     "यानी हर सौ पर तीन सेव।|Yaani har 100 par 3 saves.|B: 3 per 100",
     "कुल सेव पहली के ज़्यादा हैं। लेकिन रीच के हिसाब से दूसरी आगे है।|Kul saves pehli ke zyada hain. Lekin reach ke hisaab se doosri aage hai.",
     "Compare saves per 100 accounts reached. A: 20 ÷ 1,000 × 100 = 2. B: 15 ÷ 500 × 100 = 3. A has more saves, B has a higher save rate by reach. Use the same observation period."),
]

BRIEFS = (
    "Make a cover readable in a tiny profile grid. Use a specific five-word example.",
    "Turn a viewer question about filming in a dark room into a tutorial.",
    "Turn a rambling travel caption into a useful mini itinerary.",
    "Use a simple object match cut to join two clips filmed in different places.",
    "Test voice clarity on phone speakers without overpowering music.",
    "Demonstrate a seamless loop by matching the last frame to the first.",
    "Design a two-choice Story poll that helps plan your next tutorial.",
    "Replace a vague CTA with an answerable question about a real tradeoff.",
    "Film an overhead recipe with a phone, window light and a stable stand.",
    "Test text placement so Instagram controls do not cover the instructions.",
    "Use a three-shot wide, medium, detail sequence for a cafe Reel.",
    "Show the same photo edit as a before/after with consistent framing.",
    "Write a useful caption people might search for without stuffing keywords.",
    "Compare two similar Reels over the same period, changing just the opening.",
    "Condense a long explanation into a phone-friendly visual checklist.",
    "Make a series that still makes sense if a viewer sees part three first.",
    "Write descriptive alt text for a carousel photo using a concrete example.",
    "Use a proof shot to demonstrate that a practical tip really worked.",
    "Turn one behind-the-scenes clip into a mistake-and-fix lesson.",
    "Storyboard four different camera angles before recording a craft tutorial.",
    "Plan a collaboration with clear roles and an agreed final preview.",
    "Build a small library of original cutaways for future videos.",
    "Make numbers easier to understand with a fair visual comparison.",
    "Check that captions are readable against moving backgrounds.",
    "Translate a jargon-heavy tech tip into a plain Hindi analogy.",
    "Find the strongest frame for a cover without using misleading clickbait.",
    "Replace generic hashtags with a few descriptive ones for a local creator.",
    "Design a weekly content recap using a single useful insight.",
    "Make a quick first-time visitor guide for a creator's profile.",
)


def worksheet(lesson):
    title,old,new,hook,problem,*rest = lesson
    *steps,answer,copy = rest
    lines = [hook.split("|"),problem.split("|"),
             ["ये चार स्टेप सेव कर लो।","Ye chaar steps save kar lo."],
             ["एक छोटे से उदाहरण से समझते हैं।","Ek chhote se example se samajhte hain."]]
    labels = []
    for i,step in enumerate(steps):
        hi,roman,label = step.split("|")
        labels.append(label)
        lines.append([hi,roman,"STEP "+str(i+1)+" / 4",label.upper(),"note"+str(i)])
    lines += [answer.split("|"),["अब अपनी अगली रील पर ये आज़माकर देखो।","Ab apni agli Reel par ye aazma kar dekho."]]
    return dict(title=title, headline=[title.upper(),old,"YA "+new+"?"],
                panel=["QUICK TEST",old,"ENOUGH?"],contrast=[old,new],action=[new,"TRY KARO","PHIR DEKHO"],
                caption=copy+"\n\n#InstagramTips #CreatorTips #HindiReels",
                lines=lines, screens={"note"+str(i):[title,labels,i] for i in range(4)})


def validate(item):
    rows=item["lines"]
    if (len(rows)!=10 or not 4<=len(item["title"])<=52 or not 40<=len(item["caption"])<=650
            or re.search(r"[\u0900-\u097f]", item["title"]+item["caption"])
            or not 60<=sum(len(row[0].split()) for row in rows)<=122):
        raise ValueError("Invalid tutorial length or language")
    for j,row in enumerate(rows):
        if (len(row)!=(5 if 4<=j<=7 else 2) or not re.search(r"[\u0900-\u097f]",row[0])
                or not 3<=len(row[1])<=150 or re.search(r"[\n\u0900-\u097f]",row[1])
                or max(map(len,row[1].split()))>23):
            raise ValueError("Bad Creator Hour subtitles")
    return item


def write(number,settings=None,avoid=()):
    if number<0:
        raise ValueError("Before Creator Hour launch")
    if number<len(LAUNCH):
        return validate(LAUNCH[number])
    n=number-len(LAUNCH)
    if n<len(LESSONS):
        return validate(worksheet(LESSONS[n]))

    from purffle_shorts.llm import LLM
    model=LLM(settings)
    prompt="""Write an original Instagram creator tip in friendly everyday Hindi.
Show one specific worked example. Quote actual sample text in at least one step when writing advice.
The takeaway must agree with the steps and clarify the difference between the two words.
No claims of guaranteed growth, invented settings, engagement bait,
unverified metrics or requests for contact details. No extra props. No repeats of recent titles or hooks.
Return only JSON {"lesson":[...]} with exactly 11 strings matching the example format:
English title (max 36 characters), one short English word for the old approach, one short word for
the better alternative (both uppercase max 9 letters), hook question, problem, four ordered steps,
one takeaway, practical English Instagram caption (100-430 characters, no hashtags).
Hook, problem, steps and takeaway each use 7-11 spoken Hindi words in Devanagari, a | and the
same line transliterated into Latin letters. Each step also ends with | and an English phone note
of at most 22 characters. No other pipes, no Markdown. Keep the spoken total under 78 words."""
    brief=BRIEFS[(n-len(LESSONS))%len(BRIEFS)]
    request=json.dumps(dict(brief=brief,example=LESSONS[n%len(LESSONS)],recent=list(avoid)),ensure_ascii=False)
    for attempt in range(2):
        try:
            lesson=model.complete_json(prompt,request,temperature=.72,max_tokens=2000)["lesson"]
            if (not isinstance(lesson,list) or len(lesson)!=11 or not all(isinstance(s,str) for s in lesson)
                    or any(not re.fullmatch("[A-Z0-9 ]{1,12}",s) for s in lesson[1:3])
                    or any(lesson[0].casefold() in old.casefold() for old in avoid)
                    or any(len(s.split("|")[-1])>28 for s in lesson[5:9])
                    or re.search(r"https?://|@|guaranteed|guarantee[d]? views",str(lesson),re.I)):
                raise ValueError("Check script format")
            return validate(worksheet(lesson))
        except (ValueError,KeyError,TypeError,IndexError):
            if attempt:
                raise
            prompt+="\nCheck the 11 fields, four short step labels, 7 Hindi lines, and unique title."


def slots(now):
    """Build a rolling queue early enough to review overnight posts before bed."""
    now=now.astimezone(IST)
    first=now.replace(minute=30,second=0,microsecond=0)
    if first<=now+timedelta(minutes=12):
        first+=timedelta(hours=1)
    # Grow the lead from four hours to eleven during the afternoon.
    lead=max(4,min(11,now.hour-10))
    for offset in range(lead):
        slot=first+timedelta(hours=offset)
        if slot>=START:
            yield slot
