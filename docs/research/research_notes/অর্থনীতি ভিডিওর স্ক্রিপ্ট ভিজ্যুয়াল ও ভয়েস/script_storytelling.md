# How top economics and business explainer videos write their scripts: storytelling, hooks, retention, and why viewers enjoy them

Method note (applies to every "measured" finding below): on 2026-11-09 I downloaded the caption tracks of 16 popular recent videos from 12 of the listed channels with yt-dlp, then measured them with a small script. The script counted words per minute, sentence length, numeric expressions per 100 words, "but" per minute and questions per minute, and pulled out the first ~60 seconds and the last ~50 seconds. View counts are as listed on each channel page that day. Caveats on the method:
- WPM = total caption words ÷ caption duration. That duration includes sponsor reads, interview clips and music gaps, so pure narration speed is somewhat higher than shown.
- Sentence statistics depend on caption punctuation. Most tracks were punctuated creator or "en" tracks. Economics Explained (Australia), Wendover (Channel Tunnel) and Plain Bagel used YouTube's auto-punctuated ASR track, so their sentence statistics are less reliable. The Magnates Media track has no punctuation, so it is excluded from sentence statistics.
- The "numbers" count adds digits and scale words (million, billion, percent…), so "$5 million" counts as two.
- The "named people" count is a crude regex for two capitalised words in a row.

Videos measured (all YouTube):
- Wendover, "Why Fast Food Got So Expensive", 1.5M views: https://www.youtube.com/watch?v=hIOW2HKgzPk
- Wendover, "How the Channel Tunnel Works", 2.3M: https://www.youtube.com/watch?v=gLkbK8h_9fc
- PolyMatter, "Walmart's New Plan to Defeat Amazon", 369K: https://www.youtube.com/watch?v=t9PF8V132Y4
- PolyMatter, "Why the Average New Car Costs $50,000", 187K: https://www.youtube.com/watch?v=QEVTeJtzJFo
- Economics Explained, "Australia May Have Just Solved The Housing Crisis", 1.7M: https://www.youtube.com/watch?v=QtZfbWOkoIY
- Money Macro, "What happens when you stop taxing billionaires?", 541K: https://www.youtube.com/watch?v=Y9LOOvJ7hKw
- Patrick Boyle, "Why Germany Stopped Working", 2.4M: https://www.youtube.com/watch?v=ajH6YVhdOZU
- Modern MBA, "Why Buffets Suddenly Disappeared", 836K: https://www.youtube.com/watch?v=PU1zr8ka-0s
- Modern MBA, "How Microsoft Wasted $113 Billion on Xbox", 650K: https://www.youtube.com/watch?v=BJ3PhlQ609w
- Business Casual, "How Andrew Carnegie Became The Richest Man In The World", 4.0M, older upload: https://www.youtube.com/watch?v=LNYkor8IDoA
- Business Casual, "J.P. Morgan Documentary", 5.3M, older upload: https://www.youtube.com/watch?v=5jjdErDkDZE
- Johnny Harris, "Oligarchy is worse than you think", 4.3M: https://www.youtube.com/watch?v=4S25FfbFw4M
- Bloomberg Originals, "Why Is Everyone Leaving New Zealand?", 3.5M, 2026: https://www.youtube.com/watch?v=zIxTKc67tHU
- Company Man, "The Decline of Blockbuster...What Happened?", 2.1M, older upload: https://www.youtube.com/watch?v=5sMXR7rK40U
- Magnates Media, "The Nazi Brothers Who Started Rival Shoe Companies", 1.6M: https://www.youtube.com/watch?v=QpNJcAEI-Ts
- The Plain Bagel, "The Numbers Behind Anthropic", 1.1M: https://www.youtube.com/watch?v=6ZrgRjdJs3o

---

## 1. How top channels open their videos (first 30–60 seconds, quoted) and the hook mechanics

### Takeaway
None of the 16 measured openings starts with a self-introduction, a greeting or a definition. Each one opens on a concrete anchor: a dated, located scene; a counter-intuitive statistic; or a paradox ("looks perfect… and yet"). A tension or contrast follows within about 15 seconds, then a widening ("this isn't just about X"). Most state or imply the central question within 60–75 seconds. Faceless channels such as Wendover, PolyMatter, Modern MBA and Economics Explained hook entirely through narration plus specifics. The personality channels (Johnny Harris, Plain Bagel, Patrick Boyle) add first-person voice and humour.

### Cited Findings
**Verbatim openings (from caption tracks):**
- **Wendover, Fast Food (scene → incident → universalise).** "The backlash began with just a photo. Here, at a rest stop off of Route 95 in Darien, Connecticut, between a Subway, Dunkin' Donuts, and Sbarro, sits a McDonald's. In 2023, a traveler passing through was astonished by its prices. Instead of reaching for their wallets, they pulled out their phone to capture the absurdity. A Big Mac meal running nearly $18. … It made national news. It got so big that even McDonald's itself got involved… What gave this story such staying power was that it felt like the perfect example of a phenomena that was bigger than the Northeast and bigger than McDonald's, but instead one impacting all Americans…" — [Wendover, YouTube](https://www.youtube.com/watch?v=hIOW2HKgzPk)
  - Mechanics: a 6-word first sentence that is itself an open loop ("began with just a photo"); exact place, year and price; escalation (viral → national news → McDonald's responds); then the scale-up to "all Americans".
- **Wendover, Channel Tunnel (cinematic historical scene).** "On a gray, rainy May day in 1994, Queen Elizabeth boarded a brand new Eurostar train at its brand new London Waterloo Terminal… 75 minutes later… her train entered the Channel Tunnel, making her one of the very first of half a billion people to have now traveled between Britain and France… 25 minutes later, the train emerged into daylight… nose-to-nose with that of French President François Mitterrand." — [Wendover, YouTube](https://www.youtube.com/watch?v=gLkbK8h_9fc)
  - Mechanics: weather, date, a named person, precise durations (75 and 25 minutes) and one scale number (half a billion).
- **PolyMatter, New Car (counter-intuitive statistic plus reversal).** "Eighty-four percent of new cars sold in America aren't, in fact, 'cars' at all. They're trucks. Last year, three and a half times more Ford F-series pickups were sold than Honda Civics. It wasn't always this way… As recently as 2011, trucks made up only about half of new sales." — [PolyMatter, YouTube](https://www.youtube.com/watch?v=QEVTeJtzJFo)
  - Mechanics: the first sentence contradicts the viewer's assumption; a comparison number makes it tangible (F-series vs Civic); "It wasn't always this way" opens the "how did we get here" loop.
- **PolyMatter, Walmart (local concrete scene → escalating numbers → twist).** "When shoppers in San Antonio need a loaf of bread, the question isn't which supermarket to visit; it's which of twenty-nine Walmarts. With light traffic, you can drive from this neighborhood park to eleven Walmart stores in under 15 minutes, 25 stores in under 20 minutes, and all 29 locations in less than 25. 90% of Americans… live within 10 miles of at least one… of the company's 5,212 stores. You can find one in Kodiak, Alaska — population: fifty-five hundred… It's safe to say Walmart has truly conquered the United States of America. …And also: the world." — [PolyMatter, YouTube](https://www.youtube.com/watch?v=t9PF8V132Y4)
  - Mechanics: every claim is shown through a specific case. The central conflict question comes at 04:04–04:07: "So the real question is: who can bridge this gap first? Can Amazon conquer grocery before Walmart conquers ecommerce?" — [PolyMatter, YouTube](https://www.youtube.com/watch?v=t9PF8V132Y4)
- **Economics Explained, Australia (governing metaphor plus statistic plus stakes).** "For the last three decades, the Australian economy has been defined by two distinct types of dirt. The mineral-rich dirt that we dig up and export… and the blocks of dirt that we trade back and forth between one another for progressively higher prices. The first kind has made Australia incredibly rich, but buying and selling the second kind has also made Australians incredibly indebted. Australia has the second highest level of household debt of any country in the world… a house that looks like this, but is still somehow worth $7 million." — [Economics Explained, YouTube](https://www.youtube.com/watch?v=QtZfbWOkoIY)
  - Mechanics: a memorable reframe (housing as "dirt"); a contrast inside one sentence ("rich… but… indebted"); deadpan irony tied to a visual ("looks like this… $7 million").
- **Money Macro, Billionaires (claim → numbers → common objection → historical cases → counter-case).** "Billionaires. They are richer today than they've been in decades. But according to economists like Gabriel Zucman, they do not pay their fair share… average Americans pay an effective tax rate of about 30%. Forbes 400 richest individuals pay only 28%… every time someone talks about taxing the ultra rich, you always hear the same response. They will simply pack up their bags and leave… The UK tried taxing the rich in the 1970s and it lost the Rolling Stones and David Bowie. France tried in 2012 and lost Gérard Depardieu. Norway tried in 2022… On the other hand, the Lego and Maersk families…" — [Money Macro, YouTube](https://www.youtube.com/watch?v=Y9LOOvJ7hKw)
  - Mechanics: a one-word topic sentence; it voices the viewer's own objection; a triplet of dated, famous-name cases; then an "on the other hand" that opens the debate.
- **Patrick Boyle, Germany (ironic juxtaposition plus explicit promise of specifics).** "Germany committed to borrowing something in the order of a trillion euros last year and the first visible sign of that money in Berlin at least was a lot of traffic cones. Let me back up because the specifics here are the good part. Germany has spent most of the last century as the most fiscally cautious country in the developed world… So, in a world where the usual worry is governments that can't stop borrowing, Germany had the opposite problem." — [Patrick Boyle, YouTube](https://www.youtube.com/watch?v=ajH6YVhdOZU)
  - Mechanics: bathos (a trillion euros → traffic cones) as dry humour; "the opposite problem" inversion.
- **Bloomberg Originals, New Zealand (paradox → voices → stat → three explicit questions).** "To much of the world, New Zealand looks almost suspiciously perfect. A real Middle-earth but with a functioning democracy and more seals. Lots of seals. And yet... Everyone knows someone who's left… In the first three months of 2026, citizen departures to neighboring Australia hit a 13-year high." At 01:06–01:13: "So what's going on? Why are so many New Zealanders… leaving their home? And can the country turn things around before the exodus starts feeding itself?" — [Bloomberg Originals, YouTube](https://www.youtube.com/watch?v=zIxTKc67tHU)
- **Modern MBA, Buffets (golden-age setup that implies a fall).** "The 1980s and 1990s were the golden age of the American buffet. For just $6 at lunch or 9 at dinner, Americans could feast on unlimited beef, chicken, pasta… When the Rio's Carnival World Buffet opened in 1993 with over 300 items, it kicked off an arms race…" — [Modern MBA, YouTube](https://www.youtube.com/watch?v=PU1zr8ka-0s)
  - Mechanics: the title ("Suddenly Disappeared") supplies the loop, and the opening builds the "before" picture with prices and named chains. The Xbox video opens the same way, with a rise-before-fall pattern ("winners rarely stay on top"). — [Modern MBA, YouTube](https://www.youtube.com/watch?v=BJ3PhlQ609w)
- **Business Casual, Carnegie (classical documentary framing plus superlative statistic plus explicit promise; older upload).** "There are but a few men in the history of humanity who have accumulated fortunes like that of Andrew Carnegie, a man who was as complex as he was rich. After selling his company, his net worth would equal a staggering 2% of America's GDP. In today's video, we'll explore how one Scottish immigrant armed with just 5 years of schooling would rise from poverty to the status of the world's richest man." The sponsor mention follows at ~0:25. — [Business Casual, YouTube](https://www.youtube.com/watch?v=LNYkor8IDoA)
- **Company Man, Blockbuster (second-person nostalgia; faceless but voice-driven).** "Everyone remember Blockbuster? Not the Blockbuster that's been reduced to a punchline, the Blockbuster from back in the day… Remember walking through the doors and heading over to the new releases around the outer walls…" — [Company Man, YouTube](https://www.youtube.com/watch?v=5sMXR7rK40U)
- **Magnates Media, Adidas/Puma (tease of story elements).** "…they're both based in this tiny town in Germany… these two companies share a very controversial history filled with betrayal, sabotage and a sibling rivalry like no other… this is a story of lies, secrets and corruption. It spans two world wars and uncovers how the founders joined the Nazi party…" — [Magnates Media, YouTube](https://www.youtube.com/watch?v=QpNJcAEI-Ts)
- **Johnny Harris, Oligarchy (personality-dependent).** "I want to tell you a story. Miami, 1973. An executive from a bank in the Bahamas is flying in to go on a date. Wait, actually, I'm going to let Adam tell the Miami story. Adam is my producer…" This is followed by on-camera banter. — [Johnny Harris, YouTube](https://www.youtube.com/watch?v=4S25FfbFw4M)
- **Plain Bagel, Anthropic (personality and humour).** "…And boy oh boy, does it have it all. Revenue growth of over a thousand percent… existential risk to humankind. It's all here, baby. And today, I figured I would do the unthinkable, put down the Claude, and actually read the bloody thing." — [The Plain Bagel, YouTube](https://www.youtube.com/watch?v=6ZrgRjdJs3o)
- **Older contrast.** An older Wendover video ("How to Beat the Casino…") opened with the sponsor line ("This video was made possible by Brilliant…") before any content. — [Flexilingo transcript of Wendover](https://www.flexilingo.com/en/podcasts/7264431-wendover-productions/how-to-beat-the-casino-and-how-they-ll-stop-you-wendover-productions-58614841476). The recent Wendover and PolyMatter videos measured here put the sponsor read at the very end. — [Wendover Fast Food](https://www.youtube.com/watch?v=hIOW2HKgzPk), [PolyMatter Walmart](https://www.youtube.com/watch?v=t9PF8V132Y4)

**Creator and expert guidance on hooks:**
- MrBeast production guide (leaked September 2024; authenticity was vouched for by Rosanna Pansino via former employees, not by MrBeast's team): "The first minute of each video is the most important minute of each video." "As with almost every video on Youtube, the first minute has the most loss." "The title and thumbnail… set the expectations for the viewer… How can you know how to start your video if you don't even know what expectations the viewers have of you?" — [Alexander Jarvis transcription of memo](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/); provenance: [Passionfruit](https://passionfru.it/?p=81151)
- The same guide on minutes 1–3: "Stop telling people what they will be watching and start showing them." — [Alexander Jarvis](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/)
- Mario Joos (former MrBeast retention editor, BrightRock CEO; article dated April 29, 2026): a hook's job is to signal that "something greater-than-expected will occur later in the video". He argues that dopamine fires in anticipation of a reward, so constant rewards are not the point. The intro sets expectations; creators "spend their lives optimizing the bread sequence (i.e., the intro) and then serve a subpar steak." — [Vidpros](https://vidpros.com/insiders/mario-joos-youtube-retention-secrets/)
- Derek Muller (Veritasium, 2019, older): "unless you have a great hook to get people in it's not going to go viral." — [Rosetta transcript, "My Video Went Viral. Here's Why"](https://rosetta.to/u/veritasium/my-video-went-viral-here-s-why)
- Johnny Harris: "the first rule of YouTube is if they don't click they don't watch it". Packaging has to be "click worthy" and the content behind it "substantive". — [Colin and Samir interview transcript (Rosetta)](https://rosetta.to/u/colinandsamir/an-honest-conversation-with-johnny-harris)
- A third-party (vendor) guide claims self-introductions in the first 30 seconds "consistently cause retention drops because new viewers don't yet care who you are". This is unverified heuristic, not measured data. — [OutlierKit](https://outlierkit.com/resources/youtube-hooks-and-retention/)

### Inferences
- The measured openings fall into five reusable hook types an LLM can be told to pick from:
  - (a) a dated, located micro-scene with a person or incident (Wendover ×2, Johnny Harris);
  - (b) a counter-intuitive statistic that contradicts an assumption (PolyMatter car);
  - (c) a paradox: "looks X, and yet Y" (Bloomberg NZ, Patrick Boyle's "opposite problem");
  - (d) a governing metaphor or reframe (Economics Explained's "two types of dirt");
  - (e) a "golden age" setup whose fall the title has already promised (Modern MBA, Company Man).
- None of these openings depends on a face. Types (a)–(e) work for an AI narrator. What does not transfer: Johnny Harris's producer banter and Plain Bagel's self-deprecating "put down the Claude" (they rely on a known personality). Company Man's "Remember walking through…" nostalgia uses second-person voice but no face, so it does transfer.
- Hooks are dense in concrete nouns and numbers. In the Walmart opening, roughly 10 numbers appear in about 45 seconds; in the Wendover Fast Food opening, there is a place, a year and a price within 15 seconds.
- A tension word ("But", "And yet", "It wasn't always this way", "On the other hand") appears within the first ~15 seconds in most openings.
- The central question is made explicit at very different points: ~1:06 (Bloomberg), ~4:04 (PolyMatter Walmart). In Modern MBA's case, the title carries it.

### Gaps
- I did not find a published first-30-seconds retention number for any of these specific videos; creators don't publish them. YouTube Analytics would be the source for one's own videos.
- I could not get transcripts for every listed channel's newest videos: some downloads were rate-limited (HTTP 429), and the Bloomberg Originals and Company Man handles I tried resolved to the wrong channels. I used a search to find their videos instead.

---

## 2. Overall structures: arc, central question, open loops, chapters, mid-video turns, endings, characters, concreteness, numbers

### Takeaway
The dominant structure is a "puzzle → history/mechanism → complication → resolution/implication" arc. Beats are linked by causation or contrast ("but / so / which means / that's why"), not by "and then". In the measured videos, contrast turns ("but / yet / and yet") occur about 0.6–2.2 times per minute. Questions are used sparingly by faceless channels (0–0.6 per minute) and more by personality channels (~1 per minute for Johnny Harris). Measured sentences run to a median of about 12–21 words. Numbers run about 0.7–4 per 100 words; PolyMatter is the most numeric. Endings fall into three types: (1) a callback to the opening image or question plus a broad lesson; (2) a lyrical closing image; (3) a nuanced verdict. Several channels end abruptly on the payoff or go straight into the sponsor read.

### Cited Findings
**Measured script statistics** (method and caveats at top; URLs in the video list above):

| Video | Length | WPM | Median sentence (words) | % sentences >30 words | Numbers per 100 words | "but" per min | "?" per min |
|---|---|---|---|---|---|---|---|
| Wendover Fast Food | 19.3 min | 185 | 20 | 22% | 1.5 | 1.19 | 0.10 |
| Wendover Channel Tunnel (ASR) | 23.4 | 184 | 18 | 17% | 1.7 | n/a | 0.04 |
| PolyMatter Walmart | 19.7 | 143 | 17 | 12% | 2.8 | 0.61 | 0.20 |
| PolyMatter New Car | 16.4 | 130 | 15 | 7% | 4.1 | 0.55 | 0.06 |
| Economics Explained Australia (ASR) | 14.1 | 214 | 21 | 23% | 2.1 | n/a | 0.28 |
| Money Macro Billionaires | 18.0 | 158 | 15 | 10% | 2.8 | 1.44 | 0.50 |
| Patrick Boyle Germany | 32.6 | 145 | 17 | 13% | 1.2 | 0.77 | 0.06 |
| Modern MBA Buffets | 38.5 | 184 | 21 | 11% | 1.7 | 0.96 | 0.00 |
| Modern MBA Xbox | 45.8 | 176 | 17 | 7% | 1.7 | 0.85 | 0.02 |
| Business Casual Carnegie (older) | 13.9 | 161 | 16 | 5% | 1.5 | 1.66 | 0.22 |
| Business Casual JP Morgan (older) | 40.3 | 165 | 18 | 9% | 2.0 | 0.99 | 0.10 |
| Bloomberg NZ (includes interviews) | 11.6 | 149 | 13 | 4% | 2.3 | 1.29 | 0.60 |
| Company Man Blockbuster (older) | 12.5 | 176 | 13 | 3% | 1.3 | 2.16 | 0.56 |
| Johnny Harris Oligarchy (includes dialogue) | 48.2 | 183 | 12 | 6% | 0.8 | 1.14 | 0.98 |
| Plain Bagel Anthropic (ASR) | 17.8 | 186 | 21 | 26% | 2.1 | n/a | 0.28 |

Sources: [Wendover FF](https://www.youtube.com/watch?v=hIOW2HKgzPk), [Wendover Tunnel](https://www.youtube.com/watch?v=gLkbK8h_9fc), [PolyMatter Walmart](https://www.youtube.com/watch?v=t9PF8V132Y4), [PolyMatter Car](https://www.youtube.com/watch?v=QEVTeJtzJFo), [EE](https://www.youtube.com/watch?v=QtZfbWOkoIY), [Money Macro](https://www.youtube.com/watch?v=Y9LOOvJ7hKw), [Boyle](https://www.youtube.com/watch?v=ajH6YVhdOZU), [MMBA Buffets](https://www.youtube.com/watch?v=PU1zr8ka-0s), [MMBA Xbox](https://www.youtube.com/watch?v=BJ3PhlQ609w), [BC Carnegie](https://www.youtube.com/watch?v=LNYkor8IDoA), [BC JP Morgan](https://www.youtube.com/watch?v=5jjdErDkDZE), [Bloomberg](https://www.youtube.com/watch?v=zIxTKc67tHU), [Company Man](https://www.youtube.com/watch?v=5sMXR7rK40U), [Johnny Harris](https://www.youtube.com/watch?v=4S25FfbFw4M), [Plain Bagel](https://www.youtube.com/watch?v=6ZrgRjdJs3o). (I did not compute "but" per minute for the three ASR-only tracks.)

**Typical lengths** (from each channel's 12 most recent uploads on 2026-11-09):

| Channel | Typical length |
|---|---|
| Economics Explained | 12.5–19.7 min |
| PolyMatter | 12.8–21.4 min |
| Wendover | 14–24 min |
| Money Macro | 13–33 min |
| Plain Bagel | 13–24 min |
| Patrick Boyle | 31–46 min |
| Modern MBA | 25–46 min |
| Magnates Media | 17–125 min |

Source: yt-dlp channel listings of https://www.youtube.com/@EconomicsExplained/videos, https://www.youtube.com/@PolyMatter/videos, https://www.youtube.com/@Wendoverproductions/videos, https://www.youtube.com/@MoneyMacro/videos, https://www.youtube.com/@ThePlainBagel/videos, https://www.youtube.com/@PBoyle/videos, https://www.youtube.com/@ModernMBA/videos, https://www.youtube.com/@MagnatesMedia/videos

**Mid-video turns and open loops (timestamped pivot lines from captions):**
- Wendover Fast Food: 01:40 "Now, accompanying the general outrage… were the explanations as to how we got here." 07:27–07:30 rhetorical questions ("Would the move cannibalize lunch and dinner…?"). 13:32 "The answer came in the form of a major value push." 13:47 "And yet, if you were to go to this McDonald's location in Darien, Connecticut, a Big Mac meal would still run you nearly $18." That last line is a callback to the opening scene ~14 minutes later. — [Wendover, YouTube](https://www.youtube.com/watch?v=hIOW2HKgzPk)
- PolyMatter Walmart: 04:04 "So the real question is: who can bridge this gap first?"; 08:44 "But that's beginning to change."; 10:38 "But here's where things get interesting: it may not have to."; 11:29 "But it actually makes a lot more sense than you might think at first glance."; 15:38 "Which means, if you buy $35 of groceries, they need a whopping 28% margin just to break even on the delivery cost alone." — [PolyMatter, YouTube](https://www.youtube.com/watch?v=t9PF8V132Y4)
- Bloomberg NZ: 03:15 "So, why does Australia keep winning them over?"; 08:51 "But the national picture hides two very different economic images."; 10:30 "So how to do that?" — [Bloomberg Originals, YouTube](https://www.youtube.com/watch?v=zIxTKc67tHU)
- MrBeast guide: "We also want to do something around the 3 minute mark called a 3 minute re-engagement" and "Usually at the 6 minute mark we will include another re-engagement". Minutes 3–6 are "the next most important part of the video"; "If we can get them to watch the first half of the video there's a very high chance they'll watch to the end"; "Typically the not as good content would be in the back half of the video." — [Alexander Jarvis](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/)
- Mario Joos (2026): every cut and line should either advance the video's goal or not. Slow pacing comes from "stacked non-progressive scenes", not slow cuts. The pacing question is "how quickly am I providing new progressive material". Repetition "kills attention". Viewers should always know where they are and how much is left (title cards or segment graphics). — [Vidpros](https://vidpros.com/insiders/mario-joos-youtube-retention-secrets/)
- Trey Parker and Matt Stone's "but/therefore" rule (NYU talk, 2011 or 2014; secondary write-ups): beats should be joined by "but" or "therefore", never "and then"; if "and then" fits between beats, "you've got something pretty boring." — [Perell](https://perell.com/note/but-therefore-rule/), [The Hustle](https://thehustle.co/storytelling-secrets-netted-matt-stone-trey-parker-600-million)

**Endings (verbatim):**
- Modern MBA Buffets ends on a lyrical image: "Nobody is launching a new buffet chain, and nobody ever will. The sign by the road that promised all you could eat for $10 or less isn't coming back. That deal is gone and the family that needed it found dinner somewhere else a long time ago." — [Modern MBA, YouTube](https://www.youtube.com/watch?v=PU1zr8ka-0s)
- Bloomberg NZ calls back to the opening paradox: "New Zealand became famous as a place the world could escape to, but its next economic test is giving its own people a reason to stay or at least a reason to come back." — [Bloomberg Originals, YouTube](https://www.youtube.com/watch?v=zIxTKc67tHU)
- Patrick Boyle generalises the lesson, then points to the next video: "…the pull towards protecting what you've already got rather than building what's next, comes for every successful country eventually. Germany is just the one you can see it most clearly in right now. If you found this video interesting, you should watch this one on Scott Bessent's war with the bond market next." — [Patrick Boyle, YouTube](https://www.youtube.com/watch?v=ajH6YVhdOZU)
- Business Casual Carnegie calls back to the first line, then a rhetorical question-and-answer triplet: "As we mentioned at the beginning of this story, Carnegie was a man who was as complex as he was rich. Did he employ abusive labor techniques…? Yes. Was he hypocritical? Of course. Did he make up slander…? Absolutely. Until next time, stay smart." — [Business Casual, YouTube](https://www.youtube.com/watch?v=LNYkor8IDoA)
- Money Macro gives a nuanced verdict: "…wealth taxes alone are unlikely to be a miracle solution. But that doesn't mean that the tax system is impossible to fix…" — [Money Macro, YouTube](https://www.youtube.com/watch?v=Y9LOOvJ7hKw)
- Wendover Fast Food and PolyMatter Walmart end on the sponsor read; the content finishes just before it. — [Wendover](https://www.youtube.com/watch?v=hIOW2HKgzPk), [PolyMatter](https://www.youtube.com/watch?v=t9PF8V132Y4)
- MrBeast guide: "The video endings must always be abrupt to protect retention." "Don't ever signal the end of the video unless it's to build hype for the prize or payoff." — [Alexander Jarvis](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/)

**Characters, stakes and concreteness:**
- The business-history channels build around named people:
  - Business Casual's JP Morgan film opens with Carnegie, Rockefeller, then "one man… John Pierpont Morgan". — [Business Casual, YouTube](https://www.youtube.com/watch?v=5jjdErDkDZE)
  - Magnates opens on "Adolf and Rudolph Dassler… brothers". — [Magnates Media, YouTube](https://www.youtube.com/watch?v=QpNJcAEI-Ts)
  - Wendover's Tunnel video opens on the Queen and Mitterrand; its Fast Food video centres an anonymous but concrete "traveler". — [Wendover Tunnel](https://www.youtube.com/watch?v=gLkbK8h_9fc), [Wendover FF](https://www.youtube.com/watch?v=hIOW2HKgzPk)
- Macro-explainer channels often use a place or a group as the "character" instead (Kiwis leaving; the shoppers of San Antonio). They bring in experts' and residents' voices: Bloomberg uses interviewees, and Money Macro cites "economists like Gabriel Zucman". — [Bloomberg](https://www.youtube.com/watch?v=zIxTKc67tHU), [Money Macro](https://www.youtube.com/watch?v=Y9LOOvJ7hKw)
- Numbers come anchored to comparisons, not bare: "three and a half times more Ford F-series pickups were sold than Honda Civics" — [PolyMatter](https://www.youtube.com/watch?v=QEVTeJtzJFo); "average Americans pay… about 30%. Forbes 400… only 28%" — [Money Macro](https://www.youtube.com/watch?v=Y9LOOvJ7hKw); "net worth would equal a staggering 2% of America's GDP" — [Business Casual](https://www.youtube.com/watch?v=LNYkor8IDoA); "they need a whopping 28% margin just to break even" — [PolyMatter](https://www.youtube.com/watch?v=t9PF8V132Y4)
- Modern MBA's creator describes analysis and presentation as two distinct exercises, with finding the right story to frame the analysis as a separate job. — [Substack profile of Modern MBA](https://anele.substack.com/p/the-modern-mba)
- Johnny Harris works from a large templated script document with tables and colour coding and spends "four or five days of scripting". He wants viewers to "feel something". — [Colin and Samir transcript (Rosetta)](https://rosetta.to/u/colinandsamir/an-honest-conversation-with-johnny-harris)

### Inferences
- A realistic target for a faceless narrated script, based on the faceless channels measured:
  - median sentence 15–20 words, with no more than ~20% of sentences over 30 words;
  - 1.5–3 numeric expressions per 100 words, each paired with a comparison;
  - at least one contrast turn ("but / yet / and yet / which means") per minute;
  - 0–0.5 rhetorical questions per minute, concentrated at the central question and section transitions.
- The "callback" ending (return to the opening scene, image or question) appears in Wendover, Bloomberg and Business Casual. It is easy to check mechanically: the final paragraph should reuse a key noun from the first paragraph.
- Re-hooks at ~3 and ~6 minutes (MrBeast) correspond, in explainers, to "But here's where things get interesting" (PolyMatter ~10:38) and to new-complication lines. For a 12–20 minute explainer, a new complication or reveal every 2–4 minutes is consistent with the observed pivot timestamps.

### Gaps
- None of the channels publishes outlines or chapter-level retention data, so I could not tie a specific structural device (for example, the 4-minute central question) to measured retention.
- I found no primary source for Wendover's or PolyMatter's scripting process; Sam Denby's Oxford Union interview summary covered only topic ideation. — [Summify](https://summify.io/discover/wendover-productions-sam-denby-interview-at-the-oxford-union-_q8k3q)
- I did not obtain the Johnny Harris "How I Write" (David Perell, March 2025) transcript; only listing summaries. — [Castbox listing](https://castbox.fm/episode/Johnny-Harris%3A-Master-Storytelling-on-YouTube-|-How-I-Write-id5563709-id787324282)

---

## 3. Retention studies and creator data: retention curves, first-30-seconds drop-off, mid-video drops, length, words per minute

### Takeaway
YouTube defines the "intro" metric as the percentage still watching at 30 seconds. YouTube also marks dips (skips or exits) and says to bring compelling content earlier. Creator data (the MrBeast guide) puts the steepest loss in the first minute: about 35% of 60M clickers left in minute one on a top video. Industry benchmark numbers (about 24% average retention, about 55% lost in the first minute) come mainly from one vendor and are unverified. Mario Joos says 100M-view videos can sit near 40% retention, so absolute percentage targets are misleading. In the measured economics explainers, narration runs about 145–215 WPM, median ~171.

### Cited Findings
- YouTube Help: "Intro tells you what percentage of your audience still watched your video after the first 30 seconds." To improve it: "Modify the first 30 seconds of your video and experiment with different styles." The report compares against "all YouTube videos of similar length". "Dips highlight moments in your video that were either skipped or moments where viewers stopped watching". For top moments, YouTube suggests "introducing the compelling content earlier in the video." Spikes can mean "Your content isn't clear and your audience had to rewatch a section." — [YouTube Help](https://support.google.com/youtube/answer/9314415)
- MrBeast guide (2024 leak): "On this particular video we lost 21 million viewers in the first minute". "That represents the attention span of the 60 million people that clicked on this video". The average MrBeast video is "818 seconds or 13 minutes and 37 seconds". One video got "120 million views and the other only 45 million"; "People on average watched this video a minute and 38 seconds longer than the other video of the same length". There is a retention "crater where the brand deal is". — [Alexander Jarvis](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/)
- Mario Joos (April 2026): "I've worked on videos with over 100 million views that have a retention rate of 40%." "There's no magic percentage. Just look at the behavior." The metric that matters more is expected watch time per impression. — [Vidpros](https://vidpros.com/insiders/mario-joos-youtube-retention-secrets/)
- Retention Rabbit 2025 benchmark (secondhand only; I could not reach the original): average retention 23.7% across 75+ niches and >10,000 videos; only ~16.8% of videos exceed 50%; ~55% of viewers lost in the first minute. Videos where >65% get past the first minute reportedly show 58% higher average view duration (a correlation). — [Stripo benchmarks page](https://research.stripo.email/youtube-benchmarks), [Tubelab](https://tubelab.net/blog/youtube-audience-retention)
- Third-party claims: "Most creators lose 20 to 40 percent of viewers in the first 30 seconds", with the steepest drop in the first 5 seconds — [OutlierKit](https://outlierkit.com/resources/youtube-hooks-and-retention/). YouTube's "above typical intro" threshold is ~50% at 30 s — [Creator Essentials glossary](https://www.creatoressentials.com/glossary/intro-retention/). Both are vendor content, not YouTube data.
- Derek Muller (2019, older): YouTube's goal is "long-term satisfied watch time". An average watch time of "seven or eight minutes" is useful, which needs videos of "say 15 minutes". — [Rosetta transcript](https://rosetta.to/u/veritasium/my-video-went-viral-here-s-why)
- Paddy Galloway (secondhand summaries, 2024–2025): retention is about "telling a compelling story" more than fast cuts. He cautions against overreacting to micro dips and expects a shift toward depth over strictly fast pacing. — [Recapio summary](https://recapio.com/digest/meet-the-youtube-expert-behind-10-billion-views-paddy-galloways-full-story-by-karat). Packaging quote: "The difference between a million views and 28 million views is how you package it"; top creators reportedly spend "30% of their time" on ideation and packaging. — [Colin and Samir resource page](https://www.colinandsamir.com/resources/the-new-rules-of-youtube-from-paddy-galloway)
- Measured WPM: 130–214, median ~171. Faceless narrators: Wendover 184–185, Modern MBA 176–184, Economics Explained 214, PolyMatter 130–143 (gaps for visuals), Money Macro 158, Business Casual 161–165. — table in Section 2 (sources listed there)

### Inferences
- From the MrBeast figures: 21M lost of 60M clickers means about 35% lost in the first minute, on a video the guide calls above platform average. A first-minute loss of 35–55% is therefore normal, and the script's job is to reduce it, not to eliminate it.
- Script length: at ~165–175 WPM, a 12-minute video is about 2,000–2,100 words, 15 minutes about 2,500, and 20 minutes about 3,300–3,500. This matches the Wendover Fast Food (3,575 words / 19.3 min) and Economics Explained (3,024 / 14.1) measurements.
- Sponsor or brand segments create retention "craters" (MrBeast). Recent PolyMatter and Wendover videos put the sponsor at the end. For a faceless channel, never place a promo or self-promotion before the hook and the first re-engagement.
- Because retention percentages vary by length and niche, checkable rules should target structure (hook content, pivot frequency, re-hook spacing), not a retention percentage.

### Gaps
- No official YouTube statement gives an "ideal length" for explainers. I found none and none is claimed above.
- The Retention Rabbit numbers could not be verified against the original report.
- I found no reliable study of the WPM-to-retention relationship for narrated explainers.

---

## 4. Why viewers enjoy these videos: audience psychology

### Takeaway
Three bodies of research explain the appeal. Curiosity (an information gap) activates reward circuitry and improves memory; it peaks when viewers know a little but not the answer. Narrative transportation raises emotional response and attitude change and lowers critical counter-arguing. It is increased by identifiable characters, an imaginable plot and lifelikeness. Single concrete cases move people more than statistics, though one replication failed. Personality and dry humour (Boyle, Plain Bagel, Johnny Harris) are a strong extra draw. They are not required: several top faceless channels succeed on specificity and structure. Accuracy matters for trust. Economics Explained has drawn sustained criticism on r/badeconomics.

### Cited Findings
- **Curiosity research.**
  - Kang et al. (2009, *Psychological Science*; older but foundational): curiosity follows an inverted U against confidence, highest at moderate confidence. High curiosity activated the caudate and other reward areas and improved later memory, especially for surprising answers. — [Kang et al. PDF (CMU)](https://www.cmu.edu/dietrich/sds/docs/loewenstein/WickCandleLearning.pdf), [Berkeley abstract](https://neuroecon.berkeley.edu/papers/papers_files/Kang_PsychSci_2009.html)
  - In Loewenstein's information-gap account, curiosity rises with a small amount of initial knowledge and falls once one knows enough. — [Golman & Loewenstein (CMU)](https://www.cmu.edu/dietrich/sds/docs/golman/golman_loewenstein_curiosity.pdf)
- **Narrative transportation meta-analysis** (van Laer et al., 2014, *Journal of Consumer Research*; 132 effect sizes from 76 articles):
  - Effects of transportation: affective responses ρ = .57 (large), attitudes ρ = .44, intentions ρ = .31, beliefs ρ = .26, critical thoughts ρ = –.20.
  - Story features that increase transportation: identifiable characters ρ = .20, imaginable plot ρ = .29, verisimilitude ρ = .27.
  - Receiver attention ρ = .29.
  - Source: [van Laer et al. accepted version (City, University of London)](https://openaccess.city.ac.uk/id/eprint/6755/1/SSRN-id2033192.pdf)
- Follow-up meta-analysis (2019; 138 effect sizes): the transportation effect is stronger for commercial-domain stories, user-generated stories and single receivers. — [City Research Online](https://openaccess.city.ac.uk/id/eprint/20810/)
- **Identifiable cases vs statistics** (Small, Loewenstein & Slovic, 2007; older): people gave more to an identified child (Rokia) than to statistical victims, and adding statistics to her story reduced giving. A pre-registered replication using hypothetical donations found no support for the effect. — [Stanford GSB](https://www.gsb.stanford.edu/insights/increase-charitable-donations-appeal-heart-not-head), [summary with replication note](https://stafforini.com/works/small-2007-sympathy-callousness-impact/)
- Veritasium, "Why Anecdotes Trump Data": audiences process individual stories more readily than statistics (transcript page, secondary). — [Rosetta](https://rosetta.to/u/veritasium/why-anecdotes-trump-data)
- **Personality and humour.** A reviewer on Patrick Boyle: "he brightens his matter of fact delivery with dry humor, some of his jokes are arid and may take a few seconds to hit". Viewers credit his background as a hedge-fund manager and professor. — [Henry Precheur review](https://henry.precheur.org/youtube/1/), [Patreon about](https://www.patreon.com/PatrickBoyleOnFinance/about)
- Johnny Harris: "I want people to feel something when they watch them". He wants it to feel like "someone's genuinely interested in talking about this". — [Colin and Samir transcript (Rosetta)](https://rosetta.to/u/colinandsamir/an-honest-conversation-with-johnny-harris)
- **Relevance to the viewer's own money.** The most-viewed recent titles frame topics around the viewer's wallet or country: "Living Paycheck to Paycheck? So Is Everyone Else" (874K), "Australia May Have Just Solved The Housing Crisis" (1.7M), "Why Fast Food Got So Expensive" (1.5M), "Why the Average New Car Costs $50,000". — channel listings [Economics Explained](https://www.youtube.com/@EconomicsExplained/videos), [Wendover](https://www.youtube.com/@Wendoverproductions/videos), [PolyMatter](https://www.youtube.com/@PolyMatter/videos)
- **Contrarian framing.** Recent high-view titles take contrarian stances: "Economics Is A Junk Science" (1.2M, Economics Explained), "Why you should stop worrying about the birth rate collapse" (Money Macro), "China is Not a Socialist Utopia." (PolyMatter). — channel listings [EE](https://www.youtube.com/@EconomicsExplained/videos), [Money Macro](https://www.youtube.com/@MoneyMacro/videos), [PolyMatter](https://www.youtube.com/@PolyMatter/videos)
- **Accuracy and trust (critical viewers).**
  - r/badeconomics posters published critiques of Economics Explained's GDP/temperature and US hyperinflation claims. — [r/badeconomics thread mirror](https://lr.eu.psf.lt/r/badeconomics/comments/mt3emq/economics_explained_thinks_theres_us/guxqlyv/?context=3), [Singlelunch blog](https://singlelunch.com/2021/04/18/economics-explained-and-bad-hyperinflation-takes/)
  - A 2024 r/AskEconomics comment called Economics Explained flimsy on rigour. — [r/AskEconomics mirror](https://lr.eu.psf.lt/r/AskEconomics/comments/18xtn7u/meta_what_do_the_questions_on_this_sub_suggest)
  - These are partisan, informal sources from 2020–2024.
- **Packaging and satisfaction.** Muller: YouTube's goal is "long-term satisfied watch time" and it surveys viewers on satisfaction (2019). — [Rosetta](https://rosetta.to/u/veritasium/my-video-went-viral-here-s-why). Joos: the video must give "satisfaction during and after viewing". — [Vidpros](https://vidpros.com/insiders/mario-joos-youtube-retention-secrets/)

### Inferences
- For script rules, the research suggests:
  - Open a specific gap the viewer can partly answer. Moderate confidence maximises curiosity, so pick topics the viewer has heard of (fast food, housing, Walmart) and expose a surprising unknown.
  - Personify the economy through identifiable people and places, to raise transportation.
  - Keep claims lifelike and verifiable, since verisimilitude increases transportation and accuracy failures cost trust with the critical part of the audience.
  - Pair every key statistic with a person or place case, not in place of it.
- Faceless suitability:
  - Curiosity, narrative, concreteness, relevance and contrarian framing are all text-level and fully available to an AI narrator.
  - Dry humour transfers partly. Economics Explained's "two types of dirt" and Boyle's "traffic cones" are script-level irony, not facial.
  - Parasocial warmth (Johnny Harris banter, Plain Bagel self-deprecation, Company Man's "I don't like thinking of them as the joke…") depends on a persistent persona. Company Man shows a consistent first-person voice can work without a face.

### Gaps
- My searches for Reddit threads where viewers explain why they like Wendover, PolyMatter or Modern MBA returned nothing usable. There is no first-hand viewer-comment evidence here beyond critical r/badeconomics threads.
- I found no study measuring humour's effect on retention for explainer videos.

---

## 5. What makes a script feel AI-generated, generic or encyclopedic, and how good writers avoid it

### Takeaway
Wikipedia's editor field guide catalogues the tells:
- inflated-significance phrases ("stands as a testament", "pivotal role", "evolving landscape");
- superficial "-ing" analysis ("highlighting…, underscoring…");
- vague attributions ("experts argue");
- negative parallelisms ("not only… but also", "it's not just X, it's Y");
- reflexive triplets;
- AI vocabulary ("delve", "tapestry", "intricate", "crucial", "Additionally");
- formulaic "Despite these challenges / Future outlook" sections.

The good scripts measured here do the opposite: concrete nouns, dated scenes, named sources, anchored numbers, causal links, and verdicts. YouTube's July 2025 "inauthentic content" policy targets mass-produced, templated videos, not AI use itself.

### Cited Findings
- Wikipedia "Signs of AI writing" lists these patterns:
  - "stands/serves as", "is a testament/reminder", "pivotal/vital/significant/key role/moment", "underscores its importance", "setting the stage for", "indelible mark", "evolving landscape";
  - trailing "-ing" phrases ("highlighting/underscoring/emphasizing", "ensuring", "reflecting/symbolizing", "contributing to");
  - "valuable insights", "align/resonate with";
  - vague attributions ("Industry reports", "Observers have cited", "Experts argue");
  - formulaic "Despite these challenges" and "Future Outlook" sections;
  - AI vocabulary ("delve", "tapestry", "testament", "pivotal", "underscore", "intricate/intricacies", "meticulously", "vibrant", "garner", "bolstered", "enduring", "crucial", "showcase", "Additionally");
  - copula avoidance ("serves as", "boasts", "offers" in place of "is/has");
  - negative parallelisms ("not only … but also", "It is not just …, it's …");
  - the rule of three;
  - em-dash overuse.

  It stresses these signs are indicators, not proof. — [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- YouTube renamed its "repetitious content" monetisation policy to "inauthentic content" on July 15, 2025, targeting mass-produced or repetitive content. It said it would not require disclosure of generative AI used for productivity such as scripts. — [Plagiarism Today](https://www.plagiarismtoday.com/2025/07/08/youtube-targets-inauthentic-content/). Reports say faceless channels with templated stock footage and AI voices are the formats at risk. — [OutlierKit](https://outlierkit.com/resources/faceless-youtube-channel-demonetized/) (vendor source)
- Mario Joos's anti-generic test: could another smart person replicate the content without research? If yes, look elsewhere. Specificity creates curiosity, as in his salt example ("five specific types of salt" vs a generic tip list). Depth needs "character differentiation, strategic sequencing, true novelty, and emotional stakes." — [Vidpros](https://vidpros.com/insiders/mario-joos-youtube-retention-secrets/)
- MrBeast guide: "Stop telling people what they will be watching and start showing them." This contrasts with older-style "In today's video, we'll explore…" signposting (Business Casual Carnegie, older upload). — [Alexander Jarvis](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/), [Business Casual](https://www.youtube.com/watch?v=LNYkor8IDoA)
- Johnny Harris stresses plain language over jargon while staying rigorous. He calls taste "a very delicate thing that does not scale". — [Colin and Samir transcript (Rosetta)](https://rosetta.to/u/colinandsamir/an-honest-conversation-with-johnny-harris)
- Counter-examples of specific voice from the measured scripts:
  - "a house that looks like this, but is still somehow worth $7 million" — [Economics Explained](https://www.youtube.com/watch?v=QtZfbWOkoIY)
  - "A real Middle-earth but with a functioning democracy and more seals. Lots of seals." — [Bloomberg](https://www.youtube.com/watch?v=zIxTKc67tHU)
  - "How many people, after all, were calling the AmEx Platinum Concierge to book their next ticket to the opera and also buying Great Value brand American cheese singles?" — [PolyMatter](https://www.youtube.com/watch?v=t9PF8V132Y4)
  - "the first visible sign of that money in Berlin at least was a lot of traffic cones" — [Patrick Boyle](https://www.youtube.com/watch?v=ajH6YVhdOZU)

### Inferences
- The specific voice in these examples comes from incongruous concrete pairings (opera tickets plus cheese singles, a trillion euros plus traffic cones). An automated writer can be told to produce one such grounded juxtaposition per section.
- Encyclopedic scripts fail the but/therefore test: they list facts joined by "and then", "additionally", "furthermore". Requiring every paragraph to start with or contain a causal or contrast connective ("but / so / which means / that's why / and yet") is a mechanical fix.
- The banned-phrase list from Wikipedia can be applied directly as a lint check on generated scripts.

### Gaps
- I found no controlled study showing viewers drop off measurably on AI-sounding scripts; the evidence is editorial and platform-policy level.

---

## 6. Concrete, checkable rules for an automated writer (derived from the evidence above)

### Takeaway
The rules below are each tied to a measured value or a cited source. They are written so a script can be checked mechanically after generation: by word counts, regex counts and position checks.

### Cited Findings (the evidence each rule rests on)
- An intro is measured at 30 s and the first minute has the most loss — [YouTube Help](https://support.google.com/youtube/answer/9314415), [MrBeast guide](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/)
- Re-engagements at ~3 and ~6 min; best material early; abrupt endings — [MrBeast guide](https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/)
- Progressive material, no repetition, viewer orientation — [Mario Joos / Vidpros](https://vidpros.com/insiders/mario-joos-youtube-retention-secrets/)
- The but/therefore rule — [Perell](https://perell.com/note/but-therefore-rule/)
- Measured WPM, sentence length, number density and pivots — the 16 caption tracks in Sections 1–2 (for example, [Wendover](https://www.youtube.com/watch?v=hIOW2HKgzPk), [PolyMatter](https://www.youtube.com/watch?v=t9PF8V132Y4), [Modern MBA](https://www.youtube.com/watch?v=PU1zr8ka-0s))
- Identifiable characters, imaginable plot and verisimilitude raise transportation — [van Laer et al. 2014](https://openaccess.city.ac.uk/id/eprint/6755/1/SSRN-id2033192.pdf)
- Curiosity peaks at moderate prior knowledge — [Kang et al. 2009](https://www.cmu.edu/dietrich/sds/docs/loewenstein/WickCandleLearning.pdf)
- The AI-tell lexicon — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)

### Inferences (proposed rules; numbers are calibrated to the measured channels, not proven optima)

**Length and pace**
1. **Word budget.** Words = target minutes × 165–175 (measured median ~171 WPM). For example, 12 min ≈ 2,000–2,100 words. Slow to ~140 WPM-equivalent (fewer words) for chart-heavy sections, as PolyMatter does.

**The opening**
2. **Line 1.** The first sentence is ≤ 20 words. It must contain either (a) a place plus a time or a named person or incident, or (b) a number that contradicts a common assumption, or (c) a paradox ("looks X, and yet Y"). Banned in the first 30 s: greetings, channel name, "In today's video", "Have you ever wondered", definitions, sponsor mentions.
3. **First 30 s (≈ first 85 words).** At least 2 specific numbers, at least 1 proper noun (place, company or person) and at least 1 contrast connective ("but / yet / and yet / it wasn't always this way / the opposite").
4. **By 75 s (≈ first 210 words).** The central question or stakes are stated explicitly, either as a question ("So what's going on?") or a thesis-with-tension. A widening sentence makes it relevant to the viewer ("bigger than McDonald's… all Americans").
5. **Title promise.** The opening must visibly start paying off the title's specific claim within 30 s. The MrBeast guide holds that title and thumbnail set expectations.

**Body and pacing**
6. **Beat linking.** Every paragraph after the first contains a causal or contrast connective ("but / so / therefore / which means / that's why / and yet"). Fewer than 10% of paragraphs may start with "Additionally / Furthermore / Also / And then". Target ≥ 1 contrast turn per minute of script (≈ per 170 words); the measured range was 0.55–2.2 per minute.
7. **Re-hook cadence.** Introduce a new complication, reveal or question roughly every 2–4 minutes. For videos over 6 minutes, there must be one at ~3:00 (≈ word 500) and one at ~6:00 (≈ word 1,000). Phrase each as a promise of something better ("But here's where it gets interesting…"). Never signal the ending early.
8. **Characters.** Name a person, company or specific place in the first 60 s. After that, include at least one identifiable human actor (founder, policymaker, worker, shopper) per section. Quote or attribute experts by name ("economists like Gabriel Zucman"), never "experts say".
9. **Numbers.** 1.5–3 numeric expressions per 100 words, so a 2,000-word script carries ~30–60. Every key number gets an anchor: a comparison ("3.5× more than Civics"), a change over time ("as recently as 2011…") or a per-person or per-item translation ("$18 Big Mac meal"). No more than 3 bare numbers in a row without a sentence of interpretation.
10. **Sentences.** Median sentence 12–20 words. No more than 20% of sentences over 30 words. At least one sentence of ≤ 6 words per ~150 words, for rhythm ("They're trucks." "Lots of seals.").
11. **Questions.** 0.2–0.6 rhetorical questions per minute for a faceless narrator, concentrated at the central question and at section transitions.
12. **Specific voice.** At least one concrete, incongruous juxtaposition or deadpan aside per section (traffic cones; opera plus cheese singles; "two types of dirt"). These are script-level and need no face.

**Ending and monetisation**
13. **Ending.** The final paragraph (a) answers the central question with a clear verdict or nuanced conclusion, (b) calls back to a key noun or image from the first paragraph, and (c) generalises in one sentence ("comes for every successful country eventually"). Banned: "In conclusion", "Overall", "Only time will tell", summary recaps. End within ~2 sentences of the payoff.
14. **Sponsor or promo placement.** Never before the hook or before the first re-hook. Preferably at the end, as in recent Wendover and PolyMatter videos.

**Lint and truthfulness**
15. **AI-tell lint.** Reject or rewrite any script containing the Wikipedia AI-vocabulary or phrase list ("delve", "tapestry", "testament", "pivotal", "underscore", "intricate", "meticulous", "vibrant", "showcase", "crucial", "Additionally", "evolving landscape", "stands as", "serves as a", "not only… but also", "it's not just X, it's Y", trailing "highlighting / underscoring…"). Also reject more than 1 adjective triplet per 500 words.
16. **Replication test.** Each section must contain at least one fact that a smart person could not produce without research: a dated figure, a named source or a specific place (Joos test). Every number must be traceable to a cited source, because accuracy failures cost trust (the Economics Explained critique).

### Gaps
- These thresholds are calibrated from 16 videos and creator guidance. None has been A/B-tested on retention for an AI-narrated faceless channel. The channel's own YouTube Analytics (intro retention at 30 s, dips) is the only way to validate them.
- I found no primary data showing that a specific re-hook interval (for example, every 2 versus every 4 minutes) changes retention in long-form explainers; the 3/6-minute marks come from MrBeast entertainment content.
