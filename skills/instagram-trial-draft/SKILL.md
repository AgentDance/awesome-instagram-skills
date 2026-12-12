---
name: instagram-trial-draft
description: Check a redacted Instagram video draft against the planned Trial Reel graduation mode or Collab invitation list. Use before scheduling with PostFast, AdaptlyPost, Post Bridge or BulkPublish to catch wrong audiences, Story overrides, unintended partners and missing trial switches. Works offline.
---

# Instagram Reel draft check

Ask the owner which single video Reel they intend to publish, whether to share a trial manually or by performance, and which co-authors should receive invitations. If both trial and Collab are requested, ask which goal takes priority. Never silently remove a partner or change distribution.

## Prepare a minimal local copy

Use [examples.json](assets/examples.json) as the shape for a private file outside the repository. Make one object per draft and target account. Keep only the relevant settings below in options, preserving omissions, booleans, array shapes and spelling. Include every listed invitation. Exclude credentials, connection IDs, links, media, messages, captions and unrelated settings.

- Use a unique id up to 30 ASCII letters, digits, underscores or hyphens starting with a letter or digit.
- Set service to postfast, adaptlypost, postbridge or bulkpublish. Set goal independently to manual, auto, regular or collab. Auto requests performance-based graduation.
- Enter the planned partners as an array for collab and an empty array for other goals. Replace each real username with a consistent private alias in both lists. Use the ID format without hyphens. Compare aliases case-insensitively. A mention, user tag or paid partnership label does not count as an invitation.

| Service reference | Exact fields to retain when present |
| --- | --- |
| [PostFast](https://postfa.st/docs/posts/create) | Inside controls keep instagramPublishType, instagramTrialReelStrategy and instagramCollaborators. Use an empty controls object if absent. |
| [AdaptlyPost](https://adaptlypost.com/docs/platform-configs) | Keep contentType and exactly one instagramConfigs entry with postType, trialGraduation and collaborators. Confirm the target before removing connectionId. |
| [Post Bridge](https://www.post-bridge.com/mcp/docs) | Inside platform_configurations.instagram keep placement, is_trial_reel, trial_graduation and collaborators. Use an empty Instagram object if omitted. |
| [BulkPublish](https://www.bulkpublish.com/instagram-api/) | Keep postTypeOverrides.instagram. Inside platformSpecific.instagram keep trialReel, graduationStrategy and collaborators. Use an empty Instagram settings object if omitted. |

## Run and interpret

From the skill folder with Python 3.10+ and a fresh output directory, run locally.

```sh
python3 scripts/draft.py ~/private/drafts.json --out ~/private/review
```

Open review.html or read review.json. Check each draft ID against the source. Resolve conflicts before relying on results. A combination explicitly excluded by PostFast or AdaptlyPost is flagged. For the other two providers the reviewed fields alone leave combined support unresolved. A draft can have a goal conflict and an unresolved provider question at once. Compare all notes.

Aligned only covers the supplied mode, placement checks and partner aliases. Verify current provider limits, media, account eligibility, timing, costs and approval separately. Never use the redacted copy as a publish request. Do not send, schedule or modify anything.

For a published Collab, verify each partner accepted and appears in the byline of the same post before attributing results. A pending invite stays unconfirmed. See [Instagram Collabs](https://about.fb.com/news/2023/08/music-and-collabs-on-instagram/) for the acceptance step.
