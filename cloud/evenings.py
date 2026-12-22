"""The evening show has its own scripts and independent five-part calendar."""

RESCUE = [
    dict(title="Talk instead of typing",hook="One voice note|Three tasks",prompt="Cake, candles, balloons. Home by 6 pm. Turn this into a checklist.",
         label="Home by 6 pm",rows=["Pick up the cake","Buy candles","Get balloons"],
         choice="What would you forget?",next="Work backwards",
         lines=[
             ["पिछली बार केक लाई, मोमबत्तियाँ भूल गई!", "Last time I brought cake but forgot the candles!"],
             ["चैट जी पी टी खोलो। कीबोर्ड का माइक दबाकर बोलो, केक, मोमबत्तियाँ, गुब्बारे। छह बजे घर पहुँचना है।", "Open ChatGPT. Tap the keyboard mic. Say: cake, candles, balloons. Home by six."],
             ["बस जोड़ो, इसकी सूची बनाओ। अब तीनों काम सामने हैं!", "Add: make a checklist. Now all three tasks are here!"],
             ["तुम क्या भूलते हो? कल समय निकालेंगे।", "What do you forget? Tomorrow we work out when to leave."],
         ]),
    dict(title="Plan backwards",hook="Home by six|When to leave?",prompt="Work back from 6 pm. Travel: 20 min total. Shopping: 15. Add 10 spare.",
         label="Count back from 6 pm",rows=["20 min travel","15 shopping + 10 spare","Leave at 5:15 pm"],
         choice="How much spare time?",next="Handle a delay",
         lines=[
             ["केक की सूची तैयार। निकलूँ कितने बजे?", "Cake checklist ready. When should I leave?"],
             ["उसी चैट में बोलो, छह बजे से उल्टा गिनो। कुल सफ़र बीस मिनट, खरीदारी पंद्रह। दस मिनट और रखो।", "Count back from six. Twenty minutes for travel, fifteen for shopping, ten spare."],
             ["पैंतालीस मिनट हुए। मतलब सवा पाँच बजे निकलना है।", "Forty-five minutes total. Leave at 5:15."],
             ["पर देर हो गई तो? कल देखना।", "What if we're late? Find out tomorrow."],
         ]),
    dict(title="Rescue a late start",hook="Already 5:30|Now what?",prompt="It's 5:30. Travel still takes 20 min. Cake is essential. What can I drop or delegate?",
         label="Only 10 min to shop",rows=["Keep: cake pickup","Delegate: candles","Drop: balloons"],
         choice="What would you drop?",next="Ask a friend",
         lines=[
             ["सवा पाँच निकल गया। साढ़े पाँच हो गए!", "Missed 5:15. It's already 5:30!"],
             ["उसी चैट में बोलो, सफ़र अभी भी बीस मिनट है। केक ज़रूरी है। क्या छोड़ूँ, क्या बाँटूँ?", "Travel still takes twenty minutes. Cake is essential. What can I drop or delegate?"],
             ["केक मैं लाऊँगी। मोमबत्तियाँ दोस्त लाए। गुब्बारे छोड़ो।", "I'll get cake. A friend can bring candles. Skip balloons."],
             ["तुम क्या छोड़ते? कल दोस्त को मनाएँगे।", "What would you drop? Tomorrow we ask a friend."],
         ]),
    dict(title="Ask without sounding bossy",hook="Need a favour?|Don't give orders.",prompt="Ask a friend to bring candles by 6. Make it warm, funny and easy to say no.",
         label="A draft to check",rows=["Save my cake?", "Candles by six?", "No stress if not!"],
         choice="Funny or formal?",next="Protect the surprise",
         lines=[
             ["मोमबत्तियाँ लाओ! अरे, ये तो आदेश लग रहा है।", "Bring candles! That sounds like an order."],
             ["उसी चैट में कहो, दोस्त से हँसकर मदद माँगो। मना करने की गुंजाइश भी रखो।", "Ask a friend for help playfully. Make it easy to say no."],
             ["मेरे केक को बचाओगे? छह बजे तक मोमबत्तियाँ ला सको तो बढ़िया, वरना कोई बात नहीं।", "Save my cake? Candles by six? No stress if not!"],
             ["कल राज़ कैसे बचाएँगे?", "Tomorrow: how do we keep it secret?"],
         ]),
    dict(title="Keep the surprise secret",hook="Wrong group?|Hide the surprise",prompt="Write a family reminder for 6 pm. No birthday, cake or candle hints. Check for spoilers.",
         label="Safe for the group",rows=["Home by 6, everyone?", "No party clues", "Check recipients"],
         choice="Who nearly gave it away?",next="Surprise saved!",
         lines=[
             ["मोमबत्तियाँ मिल गईं। पर परिवार की चैट में माँ भी हैं!", "Candles sorted. But Mum's in the family chat!"],
             ["उसी चैट में लिखो, छह बजे की याद दिलाओ। जन्मदिन, केक या मोमबत्ती का ज़िक्र मत करना।", "Write a reminder for six. Don't mention birthdays, cake or candles."],
             ["सब छह बजे तक घर आ जाओगे? बस, राज़ बच गया!", "Home by six, everyone? Surprise saved!"],
             ["भेजने से पहले नाम ज़रूर जाँच लेना।", "Check the recipients before sending."],
         ]),
]

SHOWS = [
    ("AI Day Rescue","paper","Turn a messy voice note into a realistic timed plan for errands"),
    ("Room Remix","notebook","Rearrange a small bedroom using only existing furniture and your measurements"),
    ("Pocket Chef","market","Host a funny blind taste test of three fruit drinks using a chatbot"),
    ("Gift Detective","detective","Find a thoughtful low-cost gift from three clues about a friend's hobbies"),
    ("Phone Cinema","cinema","Create a five-shot family photo story on a phone without editing software"),
    ("Word Games","arcade","Turn a family joke into a silly riddle contest in a free AI chat"),
    ("Party Planner","confetti","Organise an affordable birthday picnic with a rainy-day alternative"),
    ("Closet Club","desk","Plan a week of outfits from six pieces of clothing you already have"),
    ("Pet Portraits","paper","Make a funny illustrated pet photo album with captions in an AI chat"),
    ("Home Cafe","cafe","Create and name a fun illustrated menu for a pretend home cafe"),
    ("Garden Notes","park","Plan a small balcony herb garden from daylight and pot measurements"),
    ("Family Radio","newsroom","Turn family stories into an original two-person comedy news bulletin"),
]
