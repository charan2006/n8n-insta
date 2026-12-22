"""Five clips, one evolving chat. The next prompt always uses the previous result."""
import json
import re

TRIP = [
    dict(title="Where to go?", hook="A weekend|for Rs 3,000?", prompt="From Delhi, suggest 2 weekend trips under Rs 3,000 per person.",
         label="Two ideas to check", rows=["Jaipur   /   Forts", "Agra   /   Taj Mahal"],
         choice="Jaipur or Agra?", next="Set the budget",
         lines=[
             ["तीन हज़ार में घूमने कहाँ जाएँ?", "Where can we go for Rs 3,000?"],
             ["चैट जी पी टी खोलो। लिखो, दिल्ली से दो दिन घूमना है। हर एक का बजट तीन हज़ार। दो जगह बताओ।",
              "Open ChatGPT. Ask for two places near Delhi for two days, with Rs 3,000 each."],
             ["जयपुर या आगरा? मैं तो जयपुर जाऊँगा!", "Jaipur or Agra? I vote Jaipur!"],
             ["तुम क्या चुनोगे? कल खर्च बाँटेंगे।", "Which would you pick? Tomorrow we split the budget."],
         ]),
    dict(title="Budget split", hook="Jaipur on|a budget", prompt="Split my Rs 3,000 into travel, stay, food and a buffer. Set limits.",
         label="Example limits · not fares", rows=["Travel   /   Rs 1,000", "Stay   /   Rs 1,000", "Food 700  +  Extra 300"],
         choice="Food or stay?", next="Build the route",
         lines=[
             ["जयपुर तय है, पर पैसे कम पड़ गए तो?", "Jaipur it is. What if we run out of money?"],
             ["उसी चैट में लिखो, तीन हज़ार को सफ़र, ठहरने और खाने में बाँटो। तीन सौ बचाकर रखो।",
              "In the same chat, split Rs 3,000 across travel, stay and food. Keep Rs 300 aside."],
             ["ये खर्च की सीमा है, असली दाम नहीं!", "These are limits, not actual prices!"],
             ["तुम कहाँ बचाओगे? कल रास्ता चुनेंगे।", "Where would you save? Tomorrow we plan the route."],
         ]),
    dict(title="Two-day route", hook="Two days.|No zigzags.", prompt="Group nearby Jaipur sights by day. Leave time for lunch and travel.",
         label="A draft to map-check", rows=["Day 1   /   Hawa Mahal", "Then   /   City Palace", "Day 2   /   Amer Fort"],
         choice="Palace or fort?", next="Check the facts",
         lines=[
             ["बजट बन गया। अब पूरा दिन रास्ते में बीतेगा?", "Budget sorted. Will we spend all day travelling?"],
             ["उसी चैट में कहो, पास वाली जगहें एक दिन में रखो। खाने और सफ़र का वक़्त भी जोड़ो।",
              "In the same chat, group nearby sights together. Allow time for lunch and travel."],
             ["पहले हवा महल और सिटी पैलेस। अगले दिन आमेर!", "Hawa Mahal and City Palace first. Amer the next day!"],
             ["नक्शे पर देख लो। कल जाँचेंगे, खुला भी है?", "Check the map. Tomorrow: is it even open?"],
         ]),
    dict(title="Check before you go", hook="What if|it's shut?", prompt="List what I must verify for Amer Fort. Mark anything uncertain.",
         label="Check official sources", rows=["Opening hours", "Entry fee", "Closure notices"],
         choice="What would you check?", next="Make a backup plan",
         lines=[
             ["आमेर पहुँचें और दरवाज़ा बंद मिले तो?", "What if we reach Amer and the gates are shut?"],
             ["चैट में पूछो, जाने से पहले क्या जाँचूँ? जो पक्का नहीं है, उसे अलग लिखो।",
              "Ask what to verify before going. List uncertain details separately."],
             ["समय और टिकट के दाम सरकारी वेबसाइट से मिलाऊँगा।", "I'll verify hours and fees on the official site."],
             ["सही! और बारिश हुई तो? कल दूसरा प्लान।", "Right! What if it rains? Backup plan tomorrow."],
         ]),
    dict(title="Rainy day remix", hook="Rain just|joined us!", prompt="Swap the fort for an indoor option. Keep the budget. Write a funny group text.",
         label="Group chat · draft", rows=["Rain wins this round!", "Museum instead?", "Check tickets first."],
         choice="Museum or chai?", next="Trip plan complete",
         lines=[
             ["आमेर का वक़्त देखा था, बादलों ने नहीं!", "We checked Amer's hours. The clouds didn't!"],
             ["उसी चैट में बोलो, बजट वही रखो। किले की जगह छत के नीचे कुछ सुझाओ। मज़ेदार संदेश भी लिखो।",
              "Keep the same budget. Swap the fort for an indoor option and write a funny message."],
             ["बारिश जीत गई! संग्रहालय चलें? पहले टिकट जाँच लें।", "Rain wins! Museum instead? Check tickets first."],
             ["अब तुम्हारी बारी। संग्रहालय या गरम चाय?", "Your turn. Museum or hot chai?"],
         ]),
]

KITCHEN = [
    dict(title="Shop your kitchen",hook="One carrot.|Dinner for two?",prompt="I have rice, a carrot and a potato. Suggest two dinners for two. Ask about extras.",
         label="Two ideas",rows=["Veg pulao", "Rice cutlets", "Do you have spices?"],choice="Pulao or cutlets?",next="Find missing items",
         lines=[
             ["एक गाजर, एक आलू और चावल। खाना मँगाऊँ?", "One carrot, one potato and rice. Order in?"],
             ["पहले चैट जी पी टी में लिखो, इनसे दो लोगों के लिए दो खाने सुझाओ। बाकी सामान मुझसे पूछो।", "Ask ChatGPT for two meals for two using these. Ask me about extras."],
             ["पुलाव या चावल की टिक्की? पुलाव बनाते हैं!", "Pulao or rice cutlets? Let's make pulao!"],
             ["तुम क्या चुनते? कल सामान मिलाएँगे।", "Your pick? Tomorrow we check supplies."],
         ]),
    dict(title="Skip duplicates",hook="Buying rice|again?",prompt="Make a pulao list for two. I also have oil, salt and cumin. Show only missing items.",
         label="Example: still needed",rows=["1 small onion", "Half a cup of peas"],choice="What do you have?",next="Swap an ingredient",
         lines=[
             ["पुलाव की सूची में चावल फिर आ गए!", "Rice is on our pulao list again!"],
             ["उसी चैट में लिखो, तेल, नमक और जीरा भी हैं। दो लोगों के लिए बस बचा हुआ सामान बताओ।", "Say you also have oil, salt and cumin. List only missing items for two."],
             ["अब सिर्फ़ एक प्याज़ और आधा कप मटर!", "Now just an onion and half a cup of peas!"],
             ["मटर नहीं मिले तो? कल बदलेंगे।", "No peas? We'll swap them tomorrow."],
         ]),
    dict(title="Use a substitute",hook="No peas.|Now what?",prompt="Replace the peas with beans I already have. Update the steps and the shopping list.",
         label="Updated plan",rows=["Slice the beans", "Cook with carrots", "Buy only an onion"],choice="Beans or peas?",next="Scale the portions",
         lines=[
             ["मटर तो नहीं हैं, पर बीन्स मिल गईं!", "No peas, but I found beans!"],
             ["उसी चैट में कहो, मटर की जगह बीन्स हैं। बनाने का तरीका और खरीदारी की सूची दोनों बदलो।", "Replace peas with beans. Update both the cooking steps and the shopping list."],
             ["बीन्स काटकर गाजर संग पकाऊँ। बस प्याज़ खरीदूँ!", "Cook sliced beans with carrots. Only buy an onion!"],
             ["दोस्त भी आ रहे हैं। अब कितना बनाएँ?", "Friends are coming too. How much now?"],
         ]),
    dict(title="More guests",hook="Two guests|just doubled!",prompt="Scale the pulao from 2 to 4. Show before and after. Flag seasoning to adjust by taste.",
         label="Example quantities",rows=["Rice: 1 to 2 cups", "Onion: 1 to 2", "Salt: taste first"],choice="How many guests?",next="Get the order right",
         lines=[
             ["दो दोस्तों ने और हाँ कह दी!", "Two more friends just said yes!"],
             ["चैट में कहो, पुलाव दो से चार लोगों का करो। पुरानी और नई मात्रा साथ दिखाओ।", "Scale our pulao from two to four. Show both quantities together."],
             ["एक कप चावल से दो कप। नमक भी दोगुना?", "One cup of rice becomes two. Double the salt too?"],
             ["पहले चखो! कल तय करेंगे, पहले क्या पकाएँ।", "Taste first! Tomorrow we'll plan the cooking order."],
         ]),
    dict(title="Make a cook-along",hook="Guests here.|Rice ready?",prompt="Turn our pulao for four into a checklist. Start with prep. End with a doneness check.",
         label="Cook-along checklist",rows=["Chop the vegetables", "Cook with rice", "Check a grain is soft"],choice="What would you cook?",next="Dinner plan ready",
         lines=[
             ["चार लोगों का पुलाव है। पहले क्या करूँ?", "Pulao for four. Where do I start?"],
             ["उसी चैट में लिखो, तैयारी से लेकर चावल पके या नहीं, जाँचने तक की सूची बनाओ।", "Ask for a checklist from prep to checking if the rice is cooked."],
             ["सब्ज़ी काटो, चावल संग पकाओ। एक दाना दबाकर देखो!", "Chop, cook with rice, then press a grain to check!"],
             ["अब अपनी रसोई देखो। क्या बनाओगे?", "Now check your kitchen. What will you make?"],
         ]),
]

THEMES = [
    ("AI Trip Club", "postcard", "Plan an affordable two-day trip with a chatbot"),
    ("AI Kitchen", "market", "Turn a short list of vegetables and rice into an easy dinner and a shopping list for two"),
    ("Inbox Rescue", "desk", "Turn fictional messy notes into one clear, polite email, then draft a reply"),
    ("Pet Radio", "arcade", "Make a playful radio show narrated by a fictional talking pet"),
    ("Study Buddy", "notebook", "Learn a new everyday idea with an analogy, a quiz, feedback and spaced practice"),
    ("Pocket Studio", "cinema", "Turn a hobby into a short original phone video using a chatbot as director"),
    ("Wish Factory", "confetti", "Create a funny personalized birthday treasure hunt with clues to solve"),
    ("AI Job Lab", "newsroom", "Practise one job interview with a chatbot using fictional experience, no personal details"),
    ("Smart Cart", "receipt", "Compare two fictional grocery lists, price per unit and spending limits"),
    ("Mystery Club", "detective", "Play a funny five-clue detective game together in one AI chat"),
    ("Speak Easy", "cafe", "Practise English at a restaurant by role-playing with a chatbot"),
    ("Sunday Club", "park", "Design a screen-free day out with friends using an AI chat"),
]


def concept(number):
    if number < 0:
        from evenings import SHOWS
        return SHOWS[(-number-1)%len(SHOWS)]
    cycle,index = divmod(number,len(THEMES))
    name, theme, brief = THEMES[index]
    if cycle:
        brief += " Create a completely new scenario. " + (
            "Add one funny mix-up and show how to fix it.",
            "Make this a challenge between two friends with different constraints.",
            "Solve a problem for a family with very little free time.",
            "Compare a vague first attempt with a much better next prompt.",
        )[(cycle-1)%4]
    return name, theme, brief


def caption(name, part, item):
    return (f"{name}  |  Part {part}/5: {item['title']}\n\n"
            f"{'Open ChatGPT' if part == 1 else 'In the same chat'}, try this:\n“{item['prompt']}”\n\n"
            f"{item['choice']}\n\n#EverydayAI #NoCode #AITips #PromptIdeas #{name.replace(' ', '')}")


def validate(parts):
    if not isinstance(parts, list) or len(parts) != 5:
        raise ValueError("Need five parts")
    for part,item in enumerate(parts,1):
        if not isinstance(item, dict):
            raise ValueError("Missing episode")
        for field, limit in dict(title=48, prompt=112, label=32, next=31, choice=36, hook=40).items():
            value = item.get(field)
            if not isinstance(value, str) or not value.strip() or len(value)>limit or re.search(r"[\u0900-\u097f]",value):
                raise ValueError(f"Use short English text for {field} (max {limit} characters)")
        hook = item["hook"].split("|")
        if len(hook)!=2 or not all(1<=len(s.strip())<=21 for s in hook):
            raise ValueError("Use exactly two short hook lines separated by |")
        rows = item["rows"]
        if not isinstance(rows,list) or not 2<=len(rows)<=3 or not all(isinstance(s,str) and not re.search(r"[\u0900-\u097f]",s) and 1<=len(s)<=29 for s in rows):
            raise ValueError("Use 2 or 3 short example rows, max 29 characters each")
        if len({row.strip().casefold() for row in rows})!=len(rows) or any(not row.strip() for row in rows):
            raise ValueError("Each result row needs a different concrete example")
        if len(item["lines"])!=4:
            raise ValueError("Need four dialogue turns")
        if re.search(r"\b(?:code|coding|python|javascript|sql)\b",json.dumps(item),re.I):
            raise ValueError("Use only plain language, no code or programming")
        if part == 5 and (re.search(r"\btomorrow\b",str(item),re.I) or
                          re.match(r"^(?:none|end|no next|n/a)",item["next"],re.I)):
            raise ValueError("Finish part 5 with the specific outcome, not a placeholder or cliffhanger")
        for hi,en in item["lines"]:
            if not re.search("[\u0900-\u097f]",hi) or re.search("[a-zA-Z]",hi) or not re.search("[a-zA-Z]",en) or re.search("[\u0900-\u097f]",en):
                raise ValueError("Hindi Devanagari speech and English translation only")
        if not 28<=sum(len(hi.split()) for hi,_ in item["lines"])<=48:
            raise ValueError("Use 28 to 48 Hindi words in each complete episode")
    if len({item["prompt"].lower() for item in parts})!=5:
        raise ValueError("Each prompt must advance the story")
    return parts


def write_series(number, settings):
    """Plan the entire story at once, then freeze all five scripts before part one."""
    if number==-1:
        from evenings import RESCUE
        return RESCUE
    if number in (0,1):
        return (TRIP,KITCHEN)[number]
    from purffle_shorts.llm import LLM
    name, _, brief = concept(number)
    system = """You write a five-day series of tiny tutorials for people who have never coded.
Use an ordinary free text chat, no file uploads or paid tools. Each day carries forward the
specific output of yesterday, changes one thing, and shows a concrete worked example. Begin
day 1 by opening ChatGPT. Write a new, funny but plausible situation, natural conversational
Hindi only for speech, no roman words there. All other text: plain ASCII English. Model
responses are illustrative, not verified prices, news or bookings. No private data. No celebrities.
Return JSON {\"parts\":[...]} with exactly five objects. Each object must match the example.
title <= 40 characters; hook has TWO lines joined by |, each under 18 characters;
prompt is paste-ready, under 95 characters. label under 25 characters. rows are TWO or THREE
tiny concrete example results, each under 25 characters. choice is a short question to the viewer.
next is tomorrow's step (part 5: a satisfying final payoff). Each under 26 characters.
lines is exactly FOUR pairs of [Hindi spoken line, faithful short English translation].
The four lines are Niko's question, Tara's prompt demonstration, Niko reacting to the example,
Tara's viewer challenge and bridge to tomorrow. Aim for 36 Hindi words TOTAL per day
(roughly 7 + 14 + 8 + 7). No more than 43, no fewer than 32. No tomorrow teaser on day 5."""
    system += """
Only day 1 says 'Open ChatGPT'. Days 2-5 explicitly continue the same chat. Name a detail
from the previous day in the opening question. Write lines that sound natural spoken out loud.
Your example result rows are the answer, NOT labels such as 'list ready' or 'step 1: prep'.
Each row must contain a concrete detail the viewer could use, like '1 cucumber, diced'.
Keep choices consistent with the spoken question. Check dates, maths and continuity.
For a writing task show the actual words produced. Example reply rows: "Thanks for the update.",
"I'll send it by 1 pm.", "Best, Tara". Do not put writing advice or outline headings in the rows.
Never invent real-time data, prices, availability, opening times or events. Never say
the viewer wrote code. They learn by chatting only. Proofread Hindi grammar, remove stray words and
match each translation, number and viewer choice before responding."""
    user = f"Series {number}: {name}. {brief}. Example structure only:\n"+json.dumps(KITCHEN,ensure_ascii=False)
    string = {"type":"string"}
    def array(item, lo, hi):
        return {"type":"array","items":item,"minItems":lo,"maxItems":hi}
    def obj_schema(fields):
        return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}
    episode = obj_schema({**dict.fromkeys(("title","hook","prompt","label","choice","next"),string),
                          "rows":array(string,2,3),"lines":array(array(string,2,2),4,4)})
    schema = obj_schema({"parts":array(episode,5,5)})
    llm = LLM(settings)
    for attempt in range(3):
        obj = llm.complete_json(system, user, schema=schema, max_tokens=14000, temperature=.66)
        try:
            return validate(obj["parts"])
        except (ValueError, TypeError, KeyError) as exc:
            if attempt==2:
                raise
            user = user.split("\nPrevious draft:")[0] + "\nPrevious draft:" + json.dumps(obj,ensure_ascii=False) + f"\nFix this issue: {exc}"
