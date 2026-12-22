"""Chintu & Bot. Each beat pairs a performance with its English subtitle."""

NAME = "Chintu & Bot"
TOTAL = 7
CTA = "Like and share if you enjoy this type of content. Follow for more parts!"

EPISODES = [
    dict(title="AI Wrapped", question="If your AI printed your chat history, how fast would you grab the shredder?",
         tags="#AIWrapped #StudentLife", beats=[3, 3.6, 3.6, 3.1, 5, 3.7], lines=[
             ["chintu", "बॉट! इस साल मैंने सबसे ज़्यादा क्या सीखा?", "Bot! What did I learn most this year?"],
             ["bot", "तुम्हारा टॉप टॉपिक था... फ़िक्स दिस एरर।", "Your top topic: “fix this error”."],
             ["chintu", "हाँ, पर मैंने एक्सप्लेनेशन भी तो पढ़ा होगा?", "But I read the explanations too, right?"],
             ["bot", "तीन बार। पूरे साल में।", "Three times. All year."],
             ["chintu", "बस! ये फाड़ देता हूँ। अरे... पीछे भी है?", "That’s it! I’m tearing this up. Wait… there’s more behind me?"],
             ["bot", "Same time next year?", "Same time next year?"],
         ]),
    dict(title="Make It Shorter", question="Tag the friend who cuts 2,000 words down to a title.",
         tags="#AssignmentDeadline #CollegeLife", beats=[4.4, 3, 2.8, 3.4, 3.4, 4.6], lines=[
             ["chintu", "बीस पन्ने? कल जमा करना है! बॉट, छोटा करो।", "Twenty pages? It’s due tomorrow! Bot, make it shorter."],
             ["bot", "लो। अब दस पन्ने हैं।", "There. Ten pages."],
             ["chintu", "दस कौन पढ़ेगा? और छोटा!", "Who’s reading ten? Shorter!"],
             ["bot", "अब बस टाइटल बचा है।", "Only the title is left."],
             ["chintu", "और छोटा!", "Shorter!"],
             ["bot", "Done. Nobody can blame you now.", "Done. Nobody can blame you now."],
         ]),
    dict(title="The 2 a.m. Genius", question="Who else has built an entire startup the night before a demo?",
         tags="#VibeCoding #StartupLife", beats=[4, 2.8, 3.3, 3.5, 4, 5.6], lines=[
             ["chintu", "रात के दो बजे। बॉट, एक क्लिक में नोट्स बनाने वाला ऐप बना!", "2 a.m. Bot, build me a one-click notes app!"],
             ["bot", "बन गया। ये रहा बटन।", "Built it. Here’s the button."],
             ["chintu", "भाई, मैं तो अरबपति बन गया!", "Bro, I’m a billionaire!"],
             ["chintu", "मैम, बस ये दबाइए… एक सेकंड।", "Ma’am, just press this… One second."],
             ["teacher", "चिंटू, ये काम कैसे करता है?", "Chintu, how does it work?"],
             ["bot", "Don’t look at me. You clicked ‘Accept all’.", "Don’t look at me. You clicked ‘Accept all’."],
         ]),
    dict(title="Say It Properly", question="What’s the shortest prompt you’ve ever sent with a straight face?",
         tags="#PromptEngineering #WebDevelopment", beats=[2.6, 2.7, 3.5, 6, 3, 4.2], lines=[
             ["chintu", "बॉट। कोड दे।", "Bot. Give code."],
             ["bot", "ये लो। कैलकुलेटर।", "Here. A calculator."],
             ["chintu", "अरे यार! लॉगिन पेज चाहिए था!", "Dude! I wanted a login page!"],
             ["chintu", "रिएक्ट में लॉगिन पेज बना रहा हूँ। फायरबेस लगा है। बटन क्लिक नहीं हो रहा।",
              "I’m building a React login page with Firebase. The button won’t click."],
             ["chintu", "अरे! पहली बार में चल गया!", "Whoa! It worked first try!"],
             ["bot", "Oh, so you can use words.", "Oh, so you can use words."],
         ]),
    dict(title="Confidently Wrong", question="Which imaginary function did your AI invent for you?",
         tags="#Debugging #ProgrammerHumor", beats=[3.2, 3, 3.6, 4.3, 4, 5.8], lines=[
             ["bot", "बस क्विक सॉर्ट मैजिक लगाओ। गारंटी है!", "Just use quickSortMagic(). Guaranteed!"],
             ["chintu", "एक लाइन? वाह! चला के देखता हूँ।", "One line? Nice! Let’s run it."],
             ["chintu", "गया! ये फ़ंक्शन तो है ही नहीं!", "It crashed! That function doesn’t exist!"],
             ["bot", "सॉरी। मेरी गलती। सुपर फ़िक्स बग लगाओ।", "Sorry. My bad. Try superFixBug()."],
             ["chintu", "रहने दे। आज तो डॉक्स खोल ही लेता हूँ।", "Forget it. I’m opening the official docs."],
             ["bot", "Wow. What’s that? Can I read it too?", "Wow. What’s that? Can I read it too?"],
         ]),
    dict(title="The Interview", question="Ever solved it in practice and gone completely blank in the interview?",
         tags="#CodingInterview #PlacementSeason", beats=[3.8, 3, 3, 3.7, 4, 6], lines=[
             ["chintu", "बॉट, तेरी मदद से सारे प्रैक्टिस सवाल सही!", "With your help, Bot, I aced every practice question!"],
             ["chintu", "इंटरव्यू में… बॉट नहीं है?", "Wait… no Bot in the interview?"],
             ["teacher", "एक से दस तक कैसे प्रिंट करोगे?", "How would you print one to ten?"],
             ["chintu", "वो… एक…", "Um… one…"],
             ["chintu", "बॉट, आज से सिर्फ़ हिंट देना। जवाब नहीं।", "Bot, from now on, just hints. No answers."],
             ["bot", "Finally. I was getting tired of doing your thinking.", "Finally. I was getting tired of doing your thinking."],
         ]),
    dict(title="No AI Day", question="One day without AI. Would you take the bet?",
         tags="#NoAIChallenge #DeveloperLife", beats=[3.7, 4.3, 3.5, 3.9, 4.1, 4.7], lines=[
             ["chintu", "शर्त लगा ले! पूरा दिन तेरे बिना निकाल दूँगा।", "Bet I can go a whole day without you!"],
             ["chintu", "यार, ये बग क्यों नहीं जा रहा है?", "Why won’t this bug go away?!"],
             ["chintu", "एक मिनट… यहाँ माइनस की जगह प्लस?", "Wait… plus instead of minus?"],
             ["chintu", "चल गया! मैंने खुद किया!", "It works! I fixed it myself!"],
             ["bot", "So... do you still need me?", "So... do you still need me?"],
             ["chintu", "Yes. Make this video shorter.", "Yes. Make this video shorter."],
         ]),
]


def caption(part):
    item = EPISODES[part-1]
    return (f"{NAME} · EP {part}/{TOTAL}: {item['title']}\n\n{item['question']}\n\n{CTA}\n\n"
            f"#ChintuAndBot #CodingMemes #AIMemes {item['tags']}")
