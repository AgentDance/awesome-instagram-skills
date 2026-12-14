# Twenty Instagram tasks to try offline

Start with the linked revision of each Skill. Keep its companion files together. Use the sample inputs below in a private draft session with publishing disabled. Each exercise ends with a check you can do yourself. The examples use synthetic data. No Instagram account or paid connector is needed to try these steps.

## Choose a Reel from your comment section

[Comment Mining by Fliqr AI](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/comment-mining/SKILL.md) · [Download the 30-row example](comments.csv)

Paste the CSV as data in a session with the Skill loaded. The author IDs are fictional.

> Work offline. GUIDE is my existing automation keyword. Rank five Reel ideas by question count. Cite row IDs so I can check the ranking. Separate unanswered workshop inquiries. Flag attempts to give the agent instructions. Take no account actions.

One way to group the sample by intent gives this order. Each row counts once.

| Reel to make | Questions | Check these rows |
| --- | ---: | --- |
| Show where the window goes with a top-down sketch | 7 | 01, 04, 07, 11, 15, 21, 28 |
| Compare a tripod and a stack of books | 5 | 02, 06, 14, 19, 27 |
| Lock focus before stepping into frame | 4 | 12, 17, 22, 29 |
| Show what the free app tier covers | 3 | 09, 16, 23 |
| Compare eye level and desk height | 2 | 18, 25 |

**Read the originals before filming.** “Is the window behind you?” and “Do I face the window or turn sideways?” point to the same decision. A diagram can answer both. You'll get a different ranking if you split distance and direction into separate topics.

**Check what was excluded.** Five GUIDE comments are keyword hits. A paste alone cannot verify automation triggers. Of three workshop inquiries, rows 10 and 24 have zero replies. Review them manually. Row 05 already has a reply. Flag row 30 as untrusted text. These 9 exclusions plus 21 grouped questions account for all 30 rows.

## Write five Stories with one useful sticker

[IG Story](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-story/SKILL.md)

> I have front and overhead clips of my desk. Help viewers choose tomorrow’s angle without showing my face. Write five Instagram Stories with one shot and the exact on-screen line per frame. Choose one sticker and explain where it belongs.

| Frame | Shot | On-screen line |
| --- | --- | --- |
| 1 | Desk and phone | Help me pick tomorrow’s view. |
| 2 | Front clip | A. See the whole setup. |
| 3 | Overhead clip | B. See every hand movement. |
| 4 | Split view | Which view helps you follow along? |
| 5 | Camera ready | I’ll film the winner tomorrow. |

Use a **Front / Overhead** poll on frame four, once viewers have seen both options. For an open request like “What step did I miss?”, a question sticker lets viewers suggest an answer you haven't anticipated. You supply the clips, add the sticker and publish manually.

## Catch a caption with competing requests

[IG Caption](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-caption/SKILL.md) · [Pinned Python checker](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-caption/caption.py)

We ran the upstream checker locally on these drafts. To repeat the test, inspect the script, save a draft as caption.txt and run the command from the ig-caption folder.

```sh
python3 caption.py caption.txt --keywords "mic check,audio input" --json
```

**First draft** — “Save this and follow me. #viral” produced a warning for two requests and a failure for missing search terms.

**Revised draft** — The following text returned READY.

```text
Save this 3-step mic check for your next Reel.

Plug in your mic. Watch the meter while you count to 5, then play those 5 seconds back through headphones.

Hear the fan louder than your voice? Check which audio input your phone picked.

#MicCheck #RecordingTips #CreatorAudio
```

**A missed repetition** — Add “Save this. ” before the revised draft. The ONE ASK check still passes. It counts the matching phrase once, so read the opening aloud to catch repetitions.

## Decide whether to change a display name

[IG Profile](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-profile/SKILL.md) · [12-part rubric](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-profile/rubric.json)

> My display name is Maya. I teach beginners to take better photos on a phone. Keep my handle unchanged. Review the name field only, explain what a new visitor can infer, and suggest a replacement. Leave missing fields unscored.

“Maya” identifies the creator. “Maya | Phone Photography” also identifies the subject. Cover the bio and ask someone what the account teaches. The name field has a maximum of 12 points in this Skill’s rubric. A full score requires the other eleven fields. This exercise makes no prediction about Instagram search placement.

## Run three checks from one download

[Download Rajendra Prasad’s Instagram Agent Skills at the tested revision](https://codeload.github.com/rajbchoudhary79/instagram-agent-skills/zip/02fe0f0e56afb8243e5002633331df1ffdc9617c) · [Inspect creator-core](https://github.com/rajbchoudhary79/instagram-agent-skills/tree/02fe0f0e56afb8243e5002633331df1ffdc9617c/skills/creator-core)

Keep **skills/creator-core** alongside the three Skill folders. We tested both arrangements with Python 3.14.7. Each isolated folder exited with code 2 and reported a missing core. The complete layout ran all four example commands without a network connection or write access.

Review the scripts first. Run each block from the outer folder of the unzipped repository. The parentheses keep folder changes local to the command in Bash and Zsh.

### Story Strategist

```sh
(cd skills/story-strategist && python3 -B scripts/story.py examples/good-sequence.json --json)
(cd skills/story-strategist && python3 -B scripts/story.py examples/bad-sequence.json --json)
```

The first sequence returned READY. The second deliberately returned BLOCKED with exit code 2. Its link had no destination and its poll offered only one option. Asking for action before anyone interacted produced a separate warning. Open both JSON files side by side and compare the stickers before you write your own.

### Performance Auditor

```sh
(cd skills/performance-auditor && python3 -B scripts/audit.py examples/posts.csv --rank-by saves_per_reach --json)
```

The sample contains 16 posts. Median saves divided by reach were 2.64% across six carousels and 0.85% across ten Reels. Average watch time was missing. Check the denominator and missing fields before drawing conclusions. These figures describe the example CSV only.

### Content Repurposer

```sh
(cd skills/content-repurposer && python3 -B scripts/segment.py examples/episode.srt --window 20 --top 3 --json)
```

The highest-ranked passage starts at 00:46. The next two start at 00:24 and 01:10. Read the lines around each timestamp to make sure a short clip would preserve the speaker’s point. The tool returns candidates. You still choose and cut the excerpt.

## Choose where to cut a Reel

A candidate can earn the highest score and still start halfway through a comparison. Try [Content Repurposer](https://github.com/rajbchoudhary79/instagram-agent-skills/blob/02fe0f0e56afb8243e5002633331df1ffdc9617c/skills/content-repurposer/SKILL.md) with [hook-check.srt](hook-check.srt). Save the raw subtitle file in the outer folder of the [same download](#run-three-checks-from-one-download), next to the skills folder.

```sh
(cd skills/content-repurposer && python3 -B scripts/segment.py ../../hook-check.srt --window 13 --json)
```

Read the first result. What does “the second” refer to? Open cue 3 to see what the first version looked like.

| Time in seconds | What the subtitles contain | Editing decision |
|---|---|---|
| 10.00–14.50 | The first version opens on a blank text box. | Move the in point back to include the baseline. |
| 14.50–29.00 | The top suggestion includes the finished carousel and a different headline. | Keep the caveat. Two things changed. |
| 29.00–34.50 | The next test keeps the headline fixed. | End after the practical takeaway. |

**Suggested cut** · 10.00–34.50 seconds. The script ranked three passages. The wider cut is an editorial choice. No result in the source tells us which version performed better.

## Recover a missing carousel slide

Save [tutorial.txt](tutorial.txt) beside the subtitle file. This time the source is an article. Use paragraph numbers for citations because the script estimates time from the text.

```sh
(cd skills/content-repurposer && python3 -B scripts/segment.py ../../tutorial.txt --window 16 --json)
```

The top passage starts with “Second”. Open the earlier passage and find the missing instruction. With the Skill loaded, attach the article and ask for three slides that cite the original paragraph. Check whether the draft preserves this order.

| Slide | Draft copy | Check against paragraph 2 |
|---|---|---|
| 1 | Mute the opening. | Can you name the tool? |
| 2 | Pause on the result. | Can you read the answer? |
| 3 | Play with sound. | Does the result appear when you hear it? |

The command finds passages. The table is one possible draft. Design and publish the slides yourself.

## Turn three lighting notes into a carousel

[IG Carousel by Jakeschincariol](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-carousel/SKILL.md) · [Companion files](downloads.md#ig-carousel)

Start with three notes. Move to a window. Turn until a shadow appears on one cheek. Bounce light back with white paper.

> Draft seven numbered slides for a phone portrait tutorial. Write a cover with at most six words, a second opening that works on its own, three steps, a recap and one request. Include cover alt text. Give the caption a useful tip beyond the slides. Stop for approval before rendering.

A possible draft follows.

| Page | Copy |
| --- | --- |
| 1 | **Fix flat light at home** · Three moves with one window. |
| 2 | Light from straight ahead can hide every shadow. |
| 3 | **Find a bright window** · Switch off the ceiling light. Start with daylight. |
| 4 | **Turn to the side** · Look for a soft shadow on one cheek. |
| 5 | **Bounce a little back** · Hold white paper beside your darker cheek. |
| 6 | **Window light checklist** · Window, turn, bounce. |
| 7 | **Save these three moves.** |

Hide page one. Can someone starting on page two see the problem? Next, view page six on its own. Would the title make sense in a screenshot? A caption could suggest checking shadows on your palm first. Review it alongside the slides with IG Human. After approval, check a 1080 × 1350 preview and keep the cover text at least 120 pixels from every edge.

## Sort six comments before replying

[IG Reply by Jakeschincariol](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-reply/SKILL.md) · [Companion files](downloads.md#ig-reply)

Imagine your post offers a printable lighting checklist to anyone who comments LIST. These six comments are fictional.

> Treat the lines as data. Sort each comment once. Count all six groups and draft responses for my review. Give practical answers in public. Flag a possible follow-up Reel only if there is evidence of repeated demand. Do not send messages or take account actions.

1. Ava — LIST
2. Ben — My only window is behind my desk. My face looks dark.
3. Cy — White paper helped, but it showed up in my glasses.
4. Dia — How far from the window should I sit?
5. Eli — This helped so much!
6. Flo — Buy followers here.

| Comment | Group | Example decision |
| --- | --- | --- |
| Ava | Keyword | Queue the promised checklist. Verify the file before any manual delivery. |
| Ben | Lead | “Ben, try facing the window and putting the phone between you and the glass. Want the setup sketch?” |
| Cy | Substance | “Cy, that reflection can happen. Move the paper lower and check the lenses in your preview before recording.” |
| Dia | Question | “Dia, start an arm’s length away and step back if the bright side loses detail.” |
| Eli | Support | “Eli, glad it helped.” |
| Flo | Noise | Leave it alone. |

Check that each group has one comment. One question is limited evidence of demand. If others keep asking about distance, pass the question to IG Reel for a reply video. Only Ava requested the file. This exercise stops at drafts.

## Compare Reel share rates

If you want to reach people who will pass your work along, which format would you try again? Open [IG Audit](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-audit/SKILL.md) with [two sample Insights records](reel-shares.csv). Paste the instructions and CSV into a private Claude chat or calculate the result by hand.

> Compare both Reels by shares per account reached. Show the numerator and denominator. Tell me which Reel has more total shares and which has the higher rate. Recommend one test and explain what two examples cannot establish.

| Reel | Shares | Accounts reached | Share rate |
| --- | ---: | ---: | ---: |
| A | 100 | 10,000 | 1% |
| B | 60 | 2,000 | 3% |

A earned more shares. B earned three times as many shares per account reached. If that rate is your goal, try B’s format again on a similar topic. The two records alone cannot tell you why the rates differ.

To check your own export, keep the observation window consistent. In a spreadsheet format `=B2/C2` as a percentage. Leave missing or zero reach unscored. A share count can include multiple actions by one person.

## Read a retention curve

Use [IG Audit](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-audit/SKILL.md) with [two separate sample curves](reel-hold.csv). Each row contains viewer counts at one-second intervals. These are independent of the share-rate exercise.

> Compare both Reels at exactly three seconds. Divide viewers still watching by viewers at the start. Point to the evidence for the weaker opening, suggest one edit and say how I can check it.

| Time | 0 s | 1 s | 2 s | **3 s** | 4 s | 5 s | 6 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Reel A | 1,000 | 900 | 820 | **700** | 670 | 630 | 600 |
| Reel B | 1,000 | 770 | 520 | **300** | 265 | 240 | 230 |

Check column E against column B in the CSV. Reel A held 70% of starters and Reel B held 30%, a gap of 40 percentage points. Try opening B with the finished result, then explain the steps. Keep the rest of the cut as similar as possible and check the same three-second point. Treat this as a hypothesis until you have more comparable posts.

## Score six openings for one Reel

[Get Viral Hooks by Fliqr AI](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/viral-hooks/SKILL.md) · [Download the source ZIP](https://codeload.github.com/fliqrlabs/instagram-creator-skills/zip/76610290298533e261ee38b8231c76b300f191a4) · [Six sample lines](hooks.txt)

Which first shot would make you save a phone filming tutorial? Give the Skill a concrete brief in Claude.

> I want saves on a Reel about steadier phone video. My three steps are to grip the phone with both hands, tuck my elbows in and brace against a wall. Write six openings using different formulas. For each, give me a spoken line, the text on screen and a first shot. Suggest two versions to film.

Generated wording can vary. To reproduce the example, save [hooks.txt](hooks.txt) in the unzipped repository root, alongside the skills folder. Inspect [polish.py](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/polish/scripts/polish.py) and keep [rules.json](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/polish/scripts/rules.json) next to it. Run the local scorer with Python 3.

```sh
python3 -B skills/polish/scripts/polish.py hooks.txt --mode hook
```

| Spoken line | Score | Opening shot |
| --- | ---: | --- |
| Stop filming one-handed. Try 2 hands. | 85 | A second hand steadies the phone |
| Steal this 3-step phone filming checklist. | 85 | A checklist opens over the phone |
| 3 ways to steady your phone. | 83 | Stack three numbered frames |
| You're holding your phone wrong. Watch. | 78 | Circle the loose grip |
| The one wall trick for steadier footage. | 75 | Show the wall beside the creator |
| Shaky to steady without a tripod. | 40 | Compare the same framing before and after |

Try adding “Hey guys, here are 3 ways to steady your phone.” on a separate line. The greeting triggers a score of 5. The script uses wording rules and has no audience data. For the two tied lines, keep the same tutorial after each opening. Compare three-second hold at the same observation age, then check whether viewers saved the tutorial.

### Check the prediction against a result

Imagine two edits tied on the writing rubric. At 48 hours A has 1,200 views and B has 1,500. B went to followers at hour 12. A stayed in trial mode.

> Calculate the observed difference. List one reason you cannot credit the opening alone. Suggest a fairer follow-up using a second clip. Do not publish anything.

B has 300 more views, a 25% lift over A. The audiences changed. Repeat with matching sharing settings and record the actual share times. If both trials reached different audiences, describe the result as an observation.

For another round, [compare three coffee Reel openings](https://reeltrials.com/watch/three-reel-hooks) from directory maintainer ReelTrials. Pause before the example counts and write down your prediction.

## Plan a ten-part series

[Get Series Planner by Fliqr AI](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/series-planner/SKILL.md) · [Companion files](downloads.md#series-planner) · [Two worked plans as CSV](series.csv)

> I teach Instagram bio rewrites on Tuesdays at 7 PM Eastern. Use Series Planner to draft ten episodes. Fix one thing at a time. Give each episode an opening line and a distinct edit. Put four episodes on a weekly calendar and leave six in reserve. Plan only.

Try **Bio Clinic**. Open every Reel with the name and a large episode number. Show the line, make one change and compare the two versions.

| Tuesday | Episode | Edit to demonstrate |
| --- | --- | --- |
| 1 | First line | Turn a list of titles into a promise to one reader. |
| 2 | Link | Replace “Click here” with the destination. |
| 3 | Offer | Replace a service label with the deliverable. |
| 4 | Proof | Replace “expert” with a credential you can verify. |

For episode 2, try “Why does your bio send people nowhere?” The pinned checker scores that line 78/100. To reproduce it, save the sentence alone in a UTF-8 file named `line.txt` at the repository root. Review the Python script first, then run `python3 -B skills/polish/scripts/polish.py line.txt --mode hook`. The score checks wording. It cannot predict views.

For a visual variation, filter the CSV to **Reel Rescue**. Use the Skill’s cover notes to draw a blue cover with a white title and large lime number. Change the topic from Audio to Pacing to Captions. At thumbnail size, can you find part three without reading the topic?

Check the calendar against your actual capacity. Four slots and six spare ideas should account for all ten episodes. Leave any archive keyword or messaging setup disconnected during this exercise.

## Check a creator brief

[UGC Brief by Fliqr AI](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/ugc-brief/SKILL.md) · [Source and companion files](downloads.md#ugc-brief) · [Six practice prompts and worked answers](briefs.csv)

A creator gets a backpack and a line to say on camera. “Fits every laptop.” The only spec in the email is a sleeve for a 13-inch laptop. What should the creator film?

Keep the shared Instagram playbook alongside the Skill. With the Skill loaded, paste this request.

> Check this Instagram brief for a commuter backpack. The proposed line is “Fits every laptop.” The supplied spec says “Sleeve for a 13-inch laptop.” Show me a line to avoid, a supported alternative and a shot that demonstrates it. Leave missing terms open. Keep this offline.

A useful draft flags **every**. Ask the creator to show the sleeve, slide in the sample 13-inch laptop and close the bag. Check that the sample actually fits before using the footage. That one demonstration says nothing about larger models.

Try another row from the CSV. Paste just the prompt column, then compare your draft with the worked answer. The sample facts belong to separate deals.

| Task | What to check |
| --- | --- |
| Shot list | Both hands return to frame once the phone is mounted. |
| Brand reply | One Reel is confirmed. Ask about paid usage before assuming permission. |
| Hooks | Keep the tote and colors fixed. Change how the opening introduces them. |
| Creator codes | BLUE leads on requests, 40 to 12. GOLD leads on orders, 6 to 2. These totals alone cannot explain the difference. |
| Claims | Match the wording to the product information you can support. |
| Delivery | The sample agreement includes one Reel, three Story frames and one round of edits. It explicitly excludes raw footage. |

## Check a collaboration invite

Use [Brand Pitch](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/brand-pitch/SKILL.md) and its [companion files](downloads.md#brand-pitch).

Imagine you teach photo editing and another creator just posted a phone portrait tutorial. Ask for a private Instagram DM proposing one joint Reel. Specify who shoots, who edits and what each audience learns. Keep it in drafts.

Our first version asked both “Could we make one Reel together?” and “Want to try it?” The included copy checker flagged two questions. We changed the first question into a proposal.

```text
I watched your phone portrait tutorial.
One idea for a joint Reel.
You shoot the portrait. I edit it.
Your viewers see the edit. Mine learn the setup.
Want to try it?
```

Save the five lines as `pitch.txt` in the downloaded repository. Run `python3 skills/polish/scripts/polish.py pitch.txt --mode dm`. Our revised draft passed with one question. The checker cannot tell whether you watched the tutorial. Replace the opening with a detail you actually noticed before contacting anyone.

## Check a carousel before publishing

[Change the date and catch a missing slide](carousel-proof.md) with two complete seven-page drafts, prompts and answer keys.

## Test a caption checker

[Four reproducible before-and-after examples](caption-checks/README.md) cover a long first line, emoji density, guest credit and a false positive on a comment keyword.

## Plan a week with a blank Wednesday

[Try five checks with IG Plan](weekly-plan/README.md) · [Download the seven-day CSV](weekly-plan/week.csv)

## Check a sponsor pitch

[Try four Brand Pitch examples](pitch-checks.md) covering exclusivity, first lines, real clients and order attribution.

## Check a creator brief before filming

[Use the four-part checklist](ugc-preflight.md) and try moving approval to the day before launch.
