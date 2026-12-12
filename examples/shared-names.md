# Which Instagram skill did you mean?

35 listings share 13 names. Compare what each version produces and what it needs before choosing one. The links open the reviewed instruction files.

[trial-reels (6)](#trial-reels) · [instagram-carousel (5)](#instagram-carousel) · [instagram (3)](#instagram) · [reel-editor (3)](#reel-editor) · [ig-story (2)](#ig-story) · [influencer-outreach (2)](#influencer-outreach) · [insta-carousel (2)](#insta-carousel) · [reel-analyzer (2)](#reel-analyzer) · [reel-loop (2)](#reel-loop) · [repurpose-content (2)](#repurpose-content) · [series-planner (2)](#series-planner) · [social-instagram (2)](#social-instagram) · [social-media-analytics (2)](#social-media-analytics)

## Check a local copy

Run one of these from the repository root with Python 3.10+. The lookup reads one local file or the catalog. It does not install a skill, run its instructions or contact a service.

~~~sh
python3 scripts/skill_names.py --name trial-reels
python3 scripts/skill_names.py --file /path/to/SKILL.md
~~~

An exact match covers the bytes of SKILL.md alone. Compare companion files, release and license separately. A changed line ending can prevent a match. If only the name matches, check the source manually.

A package slug, folder and declared name can differ. The groups below use the top-level name in SKILL.md. How an agent resolves a shared name depends on its installer and scope. Check the destination first. Keep alternatives in separate projects if they would write to the same folder. Preserve your edits.

The comparison covers listed GitHub skills, unflagged [registry releases](clawhub.md) and [local skills](../skills). Review permissions before connecting an account or posting.

## trial-reels

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [AttentionOS Trial Reels](https://github.com/evanbaker315/AttentionOS/blob/2ebb8615641defd38e688e58fef2edc1a0a4e2d0/modules/trial-reels/skills/trial-reels/SKILL.md) | Render alternate captions and titles from clean edits and preview a batch before scheduling it as Instagram trials. | Requires the full AttentionOS stack, its media and scheduling integrations and account approval. Check automatic sharing settings before scheduling. |
| [Kirocut Trial Reels](https://github.com/hatif03/kirocut-editor/blob/7baa3389820f8cee8e1422461c4223b5a7a18174/plugins/kirocut/skills/trial-reels/SKILL.md) | Re-cut a story, list or pitch with different opening moments and inspect each version in a review page. | Requires the full Kirocut plugin, Python 3.9+, FFmpeg, Node and its renderer. Posting requires Zernio and a connected account. Review each write. |
| [NextWork Trial Reels](https://github.com/nextwork-projects/ai-video-editor-cooked/blob/9ac7dafd5a273baf006e58a30b622636a247e923/plugins/ai-editor/skills/trial-reels/SKILL.md) | Choose alternate takes or opening lines, inspect each cut on a review page and hand approved versions to the posting step. | Python, FFmpeg, Node and the project renderer. Posting needs Zernio authorization. |
| [OpenGrowth Trial Reels](https://github.com/monid-ai/skills/blob/ee3bec4b759c063143aa7489343d62b2457fb9fb/opengrowth/skills/trial-reels/SKILL.md) | Produce a baseline and one-change variants with an edit manifest and a CSV for later measurements. | Local HyperFrames, FFmpeg and optional speech-model download. Posting is manual. |
| [Talking-head Trial Reels](https://github.com/artemnovitckii/claude-editing-skills/blob/beff6b868a8c1bdfad8661bd8a298497e75568a3/skills/trial-reels/SKILL.md) | Package the same take three ways, with a headline, a highlighted phrase or a visualized number. | FFmpeg, Node and a Groq transcription key. Multiple visual changes make this a packaging comparison. |
| [Trial Reels en español](https://github.com/clabza16/skills-edicion/blob/830dea78ccb80ac693b26aa6b52b783a006d7f19/trial-reels/SKILL.md) | Render six opening titles over the same edit, inspect each first frame and compare early retention after manual trials. | Python 3, Pillow, FFmpeg and an eligible Instagram account. Instructions are in Spanish. |

## instagram-carousel

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Canvora Instagram Carousel (ClawHub)](https://clawhub.ai/api/v1/skills/canvora-instagram-carousel/file?path=SKILL.md&version=1.4.2) | Choose a brand kit, turn a list into a deck and refine selected slides through Canvora. | Requires the Canvora CLI, an API key and service credits. The file declares version 1.1.0. Registry warnings recorded. |
| [Carousel Forge](https://github.com/madelacruzs/carousel-forge/blob/1aa2e1096b02b905de163de94d6e1f14f2c647a3/skills/instagram-carousel/SKILL.md) | Translate a slide outline into structured layouts and iterate on a rendered Instagram deck. | Requires the carousel-forge project, Node.js 20+ and Chromium via Playwright. Use cleared assets and check PNG output for overflow. |
| [Genfeed Instagram Carousel](https://github.com/genfeedai/skills/blob/4c832bdc924bd62e2438df5ea8ce4eebd8418a4e/instagram/instagram-carousel/SKILL.md) | Turn a topic into slide copy, layout notes and a caption. Hand the specification to a renderer for export. | Writing needs a brief. PNG files need a separate local renderer. |
| [Instagram Carousel Generator (ClawHub)](https://clawhub.ai/api/v1/skills/instagram-carousel-release-v1/file?path=SKILL.md&version=1.0.0) | Design a swipeable HTML carousel with portrait slides, colors and type chosen from a brand brief. | Use a browser to preview and capture the slides. Font loading may contact Google Fonts. Registry warnings recorded. |
| [Yupzao Instagram Carousel](https://github.com/Yupzao/instagram-carousel-skill/blob/25d2044d80becedae8db60aa8f7abde47d755a65/skills/instagram-carousel/SKILL.md) | Pair a slide script with a color palette and check text contrast before rendering portrait images from HTML. | Node.js and Chrome or Edge. Check the licenses for external fonts and images. |

## instagram

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Instagram Image Ad Concepts](https://github.com/treasure-data/td-skills/blob/9dc56afa428735598cf09e68edcf2958762b8a23/creative-skills/multi-channel-ad-ideation/channels/instagram/SKILL.md) | Develop several image ad concepts with distinct captions and inspect them as HTML mockups. | The preview workflow writes an HTML file and uses Treasure Data Studio tools. Supply approved product information and check copy before any campaign use. |
| [Manifold Instagram Research](https://github.com/manifoldmcp/marketing-skills/blob/c22ee20ac7faf8903a5a60cf63256cb33b994929/skills/instagram/SKILL.md) | Review public Reel patterns against an account’s own baseline and separate outside observations from private metrics. | Guidance works standalone. Live lookups use a Manifold account and credits. Provide first-party Insights for watch time and skips. |
| [Supermetrics Instagram Analytics](https://github.com/supermetrics-public/claude-marketing-plugin/blob/9a2cf968cbddbbb663584d09f9e16ac875eba71c/plugins/supermetrics-marketing/skills/instagram/SKILL.md) | Compare reach, follower growth and individual Reels for a managed account using the Instagram Insights data source. | Connect Supermetrics and grant access to the relevant account. Connector fees may apply. |

## reel-editor

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Premiere Reel Editor](https://github.com/jakob2912/claude-premiere-pro-skills/blob/316b5f336a2cce0d1a33846175cf1f7efdb9815b/skills/reel-editor/SKILL.md) | Build a vertical edit with narration, screen recordings and caption blocks on a Premiere timeline. | Apple Silicon Mac, Premiere Pro, Claude Code, Premiere MCP bridge, Node 20+, Python 3.10+, FFmpeg and a transcription model. Work on a project copy. |
| [Talking Head Reel Editor](https://github.com/nicolapocock/claude-reel-editor/blob/c6939d937900e321cb0c74000457c975dab5f425/skills/reel-editor/SKILL.md) | Transcribe a clip, clean the voice track and review branded captions and punch-ins before rendering. | Paid Claude Code, HyperFrames, Python, Node.js and FFmpeg. Optional ElevenLabs transcription sends audio off device. |
| [Video Agent Reel Editor](https://github.com/sunithvs/video-agent-skill/blob/6ccc8f2fdbd177a3306377e866c8724a512bffcb/plugins/video-editor/skills/reel-editor/SKILL.md) | Reframe a talking-head recording with timed layouts and different openings for Instagram trial variants. | macOS or Linux, FFmpeg, Node 18+, uv and Chrome or Chromium. Transcription downloads a model. |

## ig-story

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [IG Story](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-story/SKILL.md) | Write a full day of Instagram Stories with shot directions, spoken lines, one interaction and a follow-up for people who respond. | Needs a topic and assets. The creator adds stickers and handles replies. |
| [Uplika Story Planner](https://github.com/uplika/uplika-plugin/blob/0f5475e7e5482a9bc7c0a831e41677c52c630f6f/skills/ig-story/SKILL.md) | Plan individual frames and separate interactive stickers that need the Instagram app from media that can be published through Uplika. | Adapted from Jake Schincariol’s Instagram agent skill. Manual planning works without Uplika. Publishing needs a connected account, OAuth and approval per frame. |

## influencer-outreach

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [ECM Creator Outreach](https://github.com/brainbytes-dev/everything-claude-marketing/blob/35043d7f0ca19ebcdd6972286b87776c13560ece/skills/influencer/influencer-outreach/SKILL.md) | Compare potential Instagram partners, draft an introduction and specify the Reel and Story package for the campaign. | Bring approved audience data and deliverables. Treat sample benchmarks as illustrative and keep outreach in draft. Shares a skill name with Influencer Outreach. |
| [Influencer Outreach](https://github.com/milad-ahmd/agent-skills/blob/45dc009244f12e1f3f8766d74f1df70e7b37e1f4/skills/influencer-outreach/SKILL.md) | Vet Instagram partners and draft first contact, follow-ups and campaign briefs. | Use approved contact information and check each message before sending. |

## insta-carousel

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Creator Crew Carousel](https://github.com/Dhawansumit/creator-crew-instagram/blob/d473310faf106353c31f6aa0d719a874836e5b87/skills/insta-carousel/SKILL.md) | Build a swipe sequence from approved slide copy and render the slides with local brand settings. | Needs the crew folder and Python. PNG output requires Chrome or Chromium. Check every slide before sharing. |
| [Korea Archive Carousel](https://github.com/changgi/insta-carousel-skill/blob/f08476ee119520908656a06bdc5555435338324b/SKILL.md) | Trace image sources, lay out a square carousel and check the rendered slides for blank or duplicate cards. | Korean instructions. Requires Python 3, Pillow and Chrome or Edge. Check permissions for each archive image. |

## reel-analyzer

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Ekos Reel Analyzer](https://github.com/Ekos-Labs/skills/blob/9edddffe1262a961a4450a0143666a9bb965b60f/skills/reel-analyzer/SKILL.md) | Break a Reel into beats, opening type, pacing and payoff and compare outliers against the account’s history. | Python 3.9+, FFmpeg, ffprobe and yt-dlp. Check media rights and runtime downloads. Optional transcription uses Groq. Own-account analysis needs Meta access. |
| [Ootto Reel Analyzer](https://github.com/Ootto-AI/claude-content-skills/blob/691875ac3eafaf84ec0bdb0283728c85d2cb3413/skills/reel-analyzer/SKILL.md) | Map a selected Reel’s opening, pace and payoff from its frames and transcript and plan an original version. | Use an authorized file or provide the transcript and screenshots. Verify timestamps against the original and clear any reuse separately. |

## reel-loop

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Broomva Reel Loop](https://github.com/broomva/skills/blob/e0e08fec14a0c8749f1e3a5762e487857966f234/skills/video/reel-loop/SKILL.md) | Turn high-performing posts into new concepts and record approvals against the exact render before testing variants. | Requires the companion Python tooling and production adapters. Publishing and messaging are separate account actions. Check permissions, consent and the ledger before each. |
| [Reel Loop](https://github.com/bagelunit/bagelunit-reel-kit/blob/42cbf840aca03fed71c038872c14985b3ac710bb/template/.claude/skills/reel-loop/SKILL.md) | Turn a batch of mature trial results into one proposed change to the next cut, with an owner review between cycles. | BagelUnit kit, Node and either connected Instagram Insights or the kit’s metrics CSV. |

## repurpose-content

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Auto Poster Repurpose Content](https://github.com/autoposterai/agent-skills/blob/516ca92369eb8d04cfbdbdcb6ab4bed9ab404de5/skills/repurpose-content/SKILL.md) | Adapt a transcript into separate social drafts and review the Instagram opening and caption before scheduling. | Requires Auto Poster AI MCP for account and platform checks. Approve drafts and any write separately. |
| [PostEverywhere Repurpose Content](https://github.com/posteverywhere/codex-plugin/blob/f4da2ae3eb95f5ab6e9ca50452edaa3dfa3d7182/skills/repurpose-content/SKILL.md) | Plan a series from one long source, pair Instagram drafts with approved media and map each post to a destination. | The hosted PostEverywhere MCP needs sign-in. Confirm destination, timing and file sharing before uploads or scheduling. |

## series-planner

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [Ootto Series Planner](https://github.com/Ootto-AI/claude-content-skills/blob/691875ac3eafaf84ec0bdb0283728c85d2cb3413/skills/series-planner/SKILL.md) | Outline twelve Reel episodes around a recurring premise and estimate the production time each installment needs. | Bring the audience and weekly time budget. Both this and Fliqr use the skill name series-planner. Choose one per installation location. |
| [Series Planner](https://github.com/fliqrlabs/instagram-creator-skills/blob/76610290298533e261ee38b8231c76b300f191a4/skills/series-planner/SKILL.md) | Plan a recurring Instagram series with a repeatable structure and enough distinct episode ideas to sustain it. | Supply the creator profile, topic and a realistic cadence. |

## social-instagram

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [ECM Instagram Strategy](https://github.com/brainbytes-dev/everything-claude-marketing/blob/35043d7f0ca19ebcdd6972286b87776c13560ece/skills/social-media/social-instagram/SKILL.md) | Plan a mix of Instagram Reels, carousels, Stories and feed posts with separate creative outlines for each format. | Supply the audience, offer and recent Insights. Treat the listed reach multiples, engagement thresholds and posting times as unverified assumptions. |
| [Instagram Publishing Playbook](https://github.com/Muvon/octomind-tap/blob/4c383854b4ec2fdf7694e91adb0c6350ae95b53b/skills/social-instagram/SKILL.md) | Revise a Reel, carousel or Story in the author’s voice while coordinating spoken words, visual cues and captions. | Provide writing samples. Platform checks use the network and account-specific previews require authorized access. |

## social-media-analytics

| Source | Choose it to | Requirements and cautions |
| --- | --- | --- |
| [ApsteQ Social Media Analytics](https://github.com/Arsh-Singh1/content-marketing-skills/blob/dc732b4c61d8cfee82ea32431cfb34bdc54653b5/skills/social-media-analytics/SKILL.md) | Use creator-supplied Instagram numbers to identify unusual posts and decide what to test again. | Provide an export, screenshots or pasted metrics. The bundled outlier script uses Python 3. |
| [Supermetrics Organic Comparison](https://github.com/supermetrics-public/claude-marketing-plugin/blob/9a2cf968cbddbbb663584d09f9e16ac875eba71c/plugins/supermetrics-marketing/skills/social-media-analytics/SKILL.md) | Compare Instagram organic performance with other connected social channels and separate profile from post metrics. | Sign in to the Supermetrics connector with read access to the relevant accounts. Check metric definitions across networks. |
