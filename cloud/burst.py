"""Creator Circle: seven rapid 20-second 3D episodes about growing together."""

NAME = "Creator Circle"
THEME = "creator"
HASHTAGS = ("#CreatorCommunity #SmallCreators #ReelsIndia #InstagramGrowth "
            "#ReelitFeelit #ContentCreators #GrowTogether #ReelsTips #ExplorePage #NewCreator")

BURST = [
    dict(title="Alone is slow", hook="100 reels?|Still at zero?",
         prompt="Posting alone is not a strategy. Find five small creators in your niche.",
         label="Your first circle", rows=["Same niche", "Same hustle", "Same goal"],
         choice="Comment GROW", next="Build your circle",
         lines=[
             ["सौ रील्स डालीं, फिर भी व्यूज़ ज़ीरो?", "A hundred reels, and still zero views?"],
             ["अकेले पोस्ट करना रणनीति नहीं है। अपने जैसे पाँच छोटे क्रिएटर खोजो।", "Posting alone is not a strategy. Find five small creators like you."],
             ["एक ही क्षेत्र, एक ही मेहनत, एक ही लक्ष्य।", "Same niche, same hustle, same goal."],
             ["कमेंट में ग्रो लिखो, अगला कदम साथ में उठाएँगे।", "Comment GROW; we'll take the next step together."],
         ]),
    dict(title="Your first five", hook="A circle,|not a crowd",
         prompt="Pick five small creators. Watch one reel each and leave a real comment.",
         label="The daily habit", rows=["Watch till the end", "Leave one real comment", "Share one reel"],
         choice="Who is your #1?", next="Make them reply",
         lines=[
             ["पाँच लोग ही सही, पर अपने जैसे छोटे क्रिएटर हों।", "Five is enough, as long as they are small creators like you."],
             ["रोज़ एक रील पूरी देखो, सच्ची टिप्पणी करो और एक रील शेयर करो।", "Each day watch one full reel, leave an honest comment and share one."],
             ["देखो, वो भी तुम्हारा नाम याद रखेंगे।", "See, they will remember your name too."],
             ["तुम्हारा नंबर एक क्रिएटर कौन है? कमेंट करो।", "Who is your number one creator? Comment."],
         ]),
    dict(title="The 30-minute rule", hook="30 minutes?|Change reach.",
         prompt="After posting, stay 30 minutes. Reply to every comment and comment back.",
         label="First 30 minutes", rows=["10 min: reply fast", "10 min: comment back", "10 min: share a story"],
         choice="Can you spare 30?", next="Collab for reach",
         lines=[
             ["रील पोस्ट की और फ़ोन बंद? यहीं पहला मौका गया।", "Posted the reel and closed the phone? There goes the first window."],
             ["तीस मिनट वहीं रहो। हर कमेंट का जवाब दो और दूसरों को भी कमेंट करो।", "Stay for thirty minutes. Reply to every comment and comment on others too."],
             ["पहले दस मिनट जवाब, अगले दस बातचीत, आख़िरी दस शेयर।", "First ten reply, next ten talk, last ten share."],
             ["क्या तुम तीस मिनट दे सकते हो? कमेंट में लिखो।", "Can you give thirty minutes? Write in the comments."],
         ]),
    dict(title="Collab, not compete", hook="Two creators.|One reel.",
         prompt="Make one reel with a creator your size. Split the hook and tag each other.",
         label="A collab recipe", rows=["Same audio", "Two faces, one hook", "Tag each other"],
         choice="Tag your collab partner", next="Ask for one fix",
         lines=[
             ["दूसरा क्रिएटर प्रतिद्वंद्वी नहीं, तुम्हारी पहुँच है।", "Another creator is not competition; they are your reach."],
             ["अपने जैसे एक क्रिएटर के साथ एक रील बनाओ। हुक बाँटो और एक दूसरे को टैग करो।", "Make one reel with a creator your size. Split the hook and tag each other."],
             ["एक ही ऑडियो, दो चेहरे, एक कॉल टू एक्शन।", "One audio, two faces, one call to action."],
             ["अपने कॉलैब पार्टनर को कमेंट में टैग करो।", "Tag your collab partner in the comments."],
         ]),
    dict(title="Feedback that helps", hook="Nice reel.|Not feedback.",
         prompt="Ask for one specific fix: the first two seconds, the caption or the audio.",
         label="Ask one question", rows=["Hook: first 2 sec", "Caption: one clear line", "Audio: clean voice"],
         choice="What will you fix?", next="Show up daily",
         lines=[
             ["बस नाइस रील कहना फ़ीडबैक नहीं है।", "Just saying nice reel is not feedback."],
             ["साफ़ पूछो, पहले दो सेकंड, कैप्शन या आवाज़ में एक चीज़ बेहतर कैसे करूँ?", "Ask clearly: how do I improve one thing in the first two seconds, caption or voice?"],
             ["हुक पक्का करो, कैप्शन छोटा रखो, आवाज़ साफ़ रखो।", "Tighten the hook, shorten the caption, keep the voice clear."],
             ["अगली रील में तुम क्या बदलोगे? हमें बताओ।", "What will you change in your next reel? Tell us."],
         ]),
    dict(title="Small, daily, visible", hook="One reel.|Every day.",
         prompt="Post one small reel daily for 14 days. Track saves and shares, not just likes.",
         label="The 14-day game", rows=["Day 1: fix the hook", "Day 7: start a series", "Day 14: review shares"],
         choice="Day 1 starts now", next="The invite",
         lines=[
             ["बड़े वायरल का इंतज़ार मत करो, छोटी रील रोज़ डालो।", "Don't wait for a big viral hit; post one small reel daily."],
             ["चौदह दिन तक एक रील रोज़। लाइक्स नहीं, सेव और शेयर देखो।", "One reel every day for fourteen days. Track saves and shares, not likes."],
             ["पहले दिन हुक सुधारो, सातवें दिन सीरीज़ शुरू करो, चौदहवें दिन जाँचो।", "Day one fix the hook, day seven start a series, day fourteen review."],
             ["आज ही पहला दिन है। कमेंट में लिखो, शुरू!", "Today is day one. Write started in the comments!"],
         ]),
    dict(title="Comment GROW", hook="Your circle?|Starts here.",
         prompt="Comment GROW, tag one creator, and share this with them.",
         label="Do all three", rows=["Comment GROW", "Tag one creator", "Share Part 1"],
         choice="Ready to grow together?", next="Follow for more",
         lines=[
             ["अब तक तुमने अकेले कोशिश की, अब साथ में चलो।", "So far you tried alone; now let's move together."],
             ["कमेंट में ग्रो लिखो, एक क्रिएटर को टैग करो और ये रील उसे शेयर करो।", "Write GROW in the comments, tag one creator and share this reel with them."],
             ["एक छोटा कदम, तीन नए कनेक्शन।", "One small step, three new connections."],
             ["फ़ॉलो करो, ताकि अगली सीरीज़ में हम फिर मिलें।", "Follow so we meet again in the next series."],
         ]),
]


def caption(part, item):
    return (f"{NAME}  |  Part {part}/7: {item['title']}\n\n"
            f"{item['prompt']}\n\n"
            f"{item['choice']}\n\n{HASHTAGS}")
