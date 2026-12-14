# Four caption checks you can reproduce

Run [IG Caption](https://github.com/Jakeschincariol/instagram-agent-skill/blob/d03c56bb598be770c60b201f94237e5d1a4268a6/skills/ig-caption/SKILL.md) with its companion files. Try the drafts offline. The 125-character preview is an estimate. Check your own phone before posting.

Put the examples beside caption.py and run `python3 caption.py 1-before.txt`, then `python3 caption.py 1-after.txt`. Repeat for pairs 2–4. The results below use that pinned revision. No Instagram account is needed.

## 1. Check your caption preview.

A 145-character first line hides the window setup in the preview. Bring the object and the number forward.

[Original](1-before.txt) · REVIEW → [Revision](1-after.txt) · READY

> Use ig-caption on this draft for Instagram. Keep the one-window setup and three product shots visible. Run caption.py locally. Return a revised draft and the checks. Do not publish.

## 2. Trim your caption emojis.

Six flames in a short caption trigger an emoji density warning. One pair of scissors keeps a single visual cue.

[Original](2-before.txt) · REVIEW → [Revision](2-after.txt) · READY

> Use ig-caption on this draft for Instagram. Preserve the three editing actions. Use one scissors symbol instead of the flames. Run caption.py locally. Return a revised draft and the checks. Do not publish.

## 3. Fix your caption opener.

Move the guest handle to the body. Retain the credit and give the reader a reason to expand.

[Original](3-before.txt) · FIX → [Revision](3-after.txt) · READY

> Use ig-caption on this draft for Instagram. Keep the contributor credit in the body. Run caption.py locally. Return a revised draft and the checks. Do not publish.

## 4. Check your comment keyword.

The original request uses a clapper emoji after “Comment the word”. The regular expression can match “the” and still issue READY. Ask for SHOTS instead. Verify the actual trigger in your reply tool. No automation is configured here.

[Original](4-before.txt) · READY → [Revision](4-after.txt) · READY

> Use ig-caption on this draft for Instagram. The download keyword must be SHOTS. Never assume the auto-reply is set up. Run caption.py locally. Return a revised draft and the checks. Do not publish.
