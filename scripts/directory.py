"""Generate and check the public directory from reviewed, link-only records."""
import argparse
import datetime
import json
import re
from collections import Counter
from pathlib import Path

CATEGORIES = ['Strategy & niche research', 'Profile & Instagram SEO', 'Ideas, hooks & scripts',
              'Reels editing & repurposing', 'Captions & accessibility', 'Carousels & design',
              'Stories & community', 'Publishing & scheduling', 'Analytics & experiments',
              'Brand partnerships & media kits']
STAGES = ['Plan & design trials', 'Prepare variants', 'Publish trials', 'Measure & iterate']
META = 'https://about.fb.com/news/2024/12/trial-reels-try-content-non-followers-first-see-what-perfoms-best/'
WIDE = 'https://github.com/AgentDance/awesome-instagram-skills'
TRIAL = 'https://github.com/AgentDance/awesome-trial-reels-skills'

def validate(rows, view):
    seen, blobs = set(), set()
    for r in rows:
        key = r['repo'] + '/' + r['skill_path']
        ev = r['evidence']
        base = f"https://github.com/{r['repo']}/blob/{ev['pinned_ref']}/"
        if (not re.fullmatch(r'[\w.-]+/[\w.-]+', r['repo']) or '..' in r['skill_path'].split('/')
                or not all(re.fullmatch('[a-f0-9]{40}', ev[k]) for k in ('pinned_ref','blob_sha'))
                or r['source_url'] != base + r['skill_path'] or ev['url'] != r['source_url']
                or not r['install_url'].startswith(base) or r['id'] != key
                or r['canonical_id'] in seen or ev['blob_sha'] in blobs):
            raise ValueError('Duplicate or inconsistent source: ' + key)
        seen.add(r['canonical_id']); blobs.add(ev['blob_sha'])
        if (r['state'] != 'listed' or r['origin'] != 'external' or r['distribution'] != 'link_only'
                or r['repo'].lower().startswith('agentdance/')
                or not all(r.get(k) for k in ['reviewer','author','requirements','summary','license','name','family'])
                or r['runtime_status'] not in ('not_tested','not_applicable')):
            raise ValueError('Incomplete editorial evidence: ' + key)
        datetime.date.fromisoformat(r['reviewed_at'])
        if r['kind'] == 'agent-skill':
            if not r['skill_path'].endswith('SKILL.md') or r['wide_category'] not in CATEGORIES:
                raise ValueError('Invalid skill path or category: ' + key)
        elif r['kind'] != 'collection' or view == 'trial':
            raise ValueError('Invalid collection: ' + key)
        if r['trial_level'] not in ('native','aware','supporting','none'):
            raise ValueError('Invalid trial level: ' + key)
        if r['trial_level'] != 'none':
            if r['trial_stage'] not in STAGES or not r['trial_reason']:
                raise ValueError('Missing trial evidence: ' + key)
        elif view == 'trial':
            raise ValueError('General entry in the Trial Reels view: ' + key)
    if not rows or not any(r['trial_level']=='native' for r in rows):
        raise ValueError('Empty directory or missing trial-native skills')

def anchor(title):
    return re.sub('[^a-z0-9 -]', '', title.lower()).replace(' ', '-')

def nav(titles):
    return ' · '.join(f'[{t}](#{anchor(t)})' for t in titles)

def source(r):
    return f"[{r['name']}]({r['source_url']})"

def entries(rows, specialized=False):
    parts=[]
    for r in sorted(rows,key=lambda r:(STAGES.index(r['trial_stage']) if specialized else 0,r['name'].casefold())):
        license_link = f"[{r['license']}]({r['license_url']})" if r.get('license_url') else 'license unconfirmed'
        text=r['trial_reason'] if specialized and r['trial_level'] in ('supporting','aware') else r['summary']
        parts.append(f"- **{source(r)}** — {text} {r['requirements']}<br>\n  {r['author']} · [Upstream setup]({r['install_url']}) · {license_link}")
    return '\n'.join(parts)

def render(rows,view):
    validate(rows,view)
    skills=[r for r in rows if r['kind']=='agent-skill']
    by_name={r['name']:source(r) for r in skills}
    levels=Counter(r['trial_level'] for r in skills)
    checked=max(r['checked_at'] for r in rows)
    if view=='wide':
        collections=[r for r in rows if r['kind']=='collection']
        parts=['# Awesome Instagram Skills',
               f'**{len(skills)} third-party Agent Skills on GitHub** for Instagram creators and the people who work with them. Find the original instructions for a specific job, from planning a Story to reading a retention graph.',
               f"**Try a task** · Rewrite a bio with {by_name['IG Profile']} · Storyboard a swipe post with {by_name['Carousel Writer']} · Review client results with {by_name['Client Report']}.",
               '[Try nine offline examples](examples/README.md) · Rank comments, plan a Story poll, check a caption or turn a [subtitle file](examples/README.md#choose-where-to-cut-a-reel) into an edit decision.',
               '[Compare skills with the same name](examples/shared-names.md) · Choose a Trial Reels workflow by its output and dependencies, or identify a local SKILL.md offline.',
               '[Find files in the downloads](examples/downloads.md) · Browse pinned source archives, companion scripts, shared references and upstream terms.',
               '[Explore ClawHub releases and publisher guides](examples/clawhub.md) · Check the version, required access and file checksum for each additional release.',
               '## Original skills by ReelTrials',
               'These local tools are maintained here and counted separately. Copy the complete folder under [skills](skills) into your agent’s skills directory. All work offline with Python 3.10+.',
               '- [Collab Check](skills/instagram-collab-check/SKILL.md) · Compare invitations, joint bylines and reporting exports. Hand off one row per confirmed post to Collab Report.\n'
               '- [Trial Draft](skills/instagram-trial-draft/SKILL.md) · Check a Reel draft against the requested sharing mode and Collab list across four scheduling tools.\n'
               '- [Usage Calendar](skills/instagram-usage-calendar/SKILL.md) · Track repost and ad dates separately. Resolve missing start dates before adding calendar reminders.\n'
               '- [Creator Codes](skills/instagram-creator-codes/SKILL.md) · Compare Instagram keyword requests with distinct Shopify orders by creator code. Check refunds and repeated order lines offline.\n'
               '- [Follower Balance](skills/instagram-follower-balance/SKILL.md) · Check why Reel follows and profile growth can differ. Reconcile account totals and spot gaps in daily reports.\n'
               '- [Reel Retention](skills/instagram-reel-retention/SKILL.md) · See whether an opening still leads after the transition. Step through two local cuts alongside the retention readings.\n'
               '- [Insights Clock](skills/instagram-insights-clock/SKILL.md) · Translate follower activity times across time zones, compare uncertain chart labels and export verified test slots to a calendar.\n'
               '- [Reel Series Index](skills/instagram-reel-series-index/SKILL.md) · Turn approved Reel links into a mobile episode guide with a shareable address for each part.\n'
               '- [Reel Baseline](skills/instagram-reel-baseline/SKILL.md) · Compare typical views before and after a breakout Reel. Exclude its variants, inspect representative originals and test how much one omission per side matters.\n'
               '- [Comment DM Audit](skills/instagram-comment-dm-audit/SKILL.md) · Check Manychat Runs and Sends or match keyword comments to the actual resources sent for each Reel. Works offline.\n'
               '- [Collab Report](skills/instagram-collab-report/SKILL.md) · Reconcile creator and brand snapshots of shared posts. Count each post once and separate attributed follows from account growth.\n'
               '- [Trial Hook Review](skills/instagram-trial-hook-review/SKILL.md) · Compare skip rate and watch time for two matched openings at one checkpoint. See how display precision affects the decision.\n'
               '- [Story Split](skills/instagram-story-split/SKILL.md) · Cut a long video at pauses, keep subtitle cues together and listen across each join. Requires FFmpeg and ffprobe.\n'
               '- [Saved Library](skills/instagram-saved-library/SKILL.md) · Search old Instagram saves by creator, text, folder and saved month. Export a shortlist without uploading your archive.\n'
               '- [Instagram Link Audit](skills/instagram-link-audit/SKILL.md) · Build separate Story and bio links, compare redirect labels and keep shared GA4 sessions in one group.\n'
               '- [Panorama Carousel](skills/instagram-panorama-carousel/SKILL.md) · Split a wide still into numbered PNGs, keep marked subjects away from cuts and preview each halfway swipe. Requires Pillow 10.1+.\n'
               '- [Bilingual Reel](skills/instagram-bilingual-reel/SKILL.md) · Merge two SRT files by time, inspect gaps and preview the combined captions over a local video.\n'
               '- [Reel Delivery](skills/instagram-reel-delivery/SKILL.md) · Match finished cuts to a brand order, inspect frame samples and pack reviewed variants in a ZIP with checksums. Requires FFmpeg and ffprobe.\n'
               '- [Reel Audio](skills/instagram-reel-audio/SKILL.md) · Switch between a stereo Reel and its mono mix at the same timestamp. Check one-sided recordings and export a chosen microphone separately. Requires FFmpeg and ffprobe.\n'
               '- [Story Reach](skills/instagram-story-reach/SKILL.md) · Compare the first and last Story frames, bound the audience they share with every other frame and draft a client note.\n'
               '- [Trial Share Review](skills/instagram-trial-share-review/SKILL.md) · Separate view growth confirmed after sharing from the uncertain interval between two Trial Reel snapshots.\n'
               '- [Reel Archive](skills/instagram-reel-archive/SKILL.md) · Find older clips by caption or date across Instagram export ZIPs and copy only selected matches.\n'
               '- [Reel Variant Check](skills/instagram-reel-variant-check/SKILL.md) · Compare two local 9:16 exports and flag picture or sound changes beyond the intended opening. Requires Pillow 10.1+, FFmpeg and ffprobe.\n'
               '- [Reel Retest](skills/instagram-reel-retest/SKILL.md) · Choose a historical Reel by follows and follows per 1,000 views. See which candidates drop out with one fewer follow. Accepts Trial Checkpoints logs.\n'
               '- [Carousel Alt Text](skills/instagram-carousel-alt-text/SKILL.md) · Keep descriptions paired with photos after a reorder and export numbered text files plus a continuous transcript. Requires Pillow 10.1+.\n'
               '- [Reel Media Kit](skills/instagram-reel-media-kit/SKILL.md) · Summarize typical Instagram views at a fixed post age and include your own itemized quote on a printable card.\n'
               '- [Reel Subtitle Check](skills/instagram-reel-subtitle-check/SKILL.md) · Measure SRT cues with your local font, preview line breaks and flag overlapping timestamps before export. Requires Pillow 10.1+.\n'
               '- [Mixed Carousel](skills/instagram-mixed-carousel/SKILL.md) · Fit landscape photos, vertical images and video clips to one canvas with borders, ordered exports and a proof sheet. Requires Pillow 10.1+ and FFmpeg for clips.\n'
               '- [Reel Period Views](skills/instagram-reel-period-views/SKILL.md) · Compare two lifetime exports and split observed gains between new and older Reels in an offline HTML report.\n'
               '- [Trial Checkpoints](skills/instagram-trial-checkpoints/SKILL.md) · Create a local review calendar for staggered trials and flag mismatched snapshots in a CSV log.\n'
               '- [Reel View Check](skills/instagram-reel-view-check/SKILL.md) · Check Instagram, Facebook and combined views without double-counting a cross-post. Start with the [CSV template](skills/instagram-reel-view-check/assets/views.csv).\n'
               '- [Cover Crop Check](skills/instagram-cover-crop-check/SKILL.md) · Preview a cover in several shapes and calculate how far to move a title to keep it visible. Requires Pillow 10.1+.',
               '## Choose a workflow',
               f"- **Review trial and Collab settings.** Inspect a draft from {by_name['PostFast Social Post']}, {by_name['AdaptlyPost Instagram Settings']}, {by_name['Post Bridge Agent Mode']} or {by_name['BulkPublish Platform Reference']} with [Trial Draft](skills/instagram-trial-draft/SKILL.md). Match the published link and acceptance in [Collab Check](skills/instagram-collab-check/SKILL.md), then reconcile shared metrics in [Collab Report](skills/instagram-collab-report/SKILL.md).",
               f"- **Review sponsored Reel dates.** Specify placements with {by_name['UGC Brief']}, review assets with {by_name['UGC Ad Production Review']} and put confirmed dates in [Usage Calendar](skills/instagram-usage-calendar/SKILL.md).",
               f"- **Compare two creator codes.** Set up tracking with {by_name['Creator Campaign Measurement Plan']}. Check requests and orders with [Creator Codes](skills/instagram-creator-codes/SKILL.md) before reviewing attribution with {by_name['Edge Creator ROI Review']}.",
               f"- **Explain a flat follower count.** Collect snapshots with {by_name['Statur Social Analytics']}. Compare account events with [Follower Balance](skills/instagram-follower-balance/SKILL.md) and document unresolved differences in {by_name['Nova Monthly Report']}.",
               f"- **Check the transition after a reveal.** Plan the opening with {by_name['Frank Riemer Short-Form Hooks']}. Mark the handoff in [Reel Retention](skills/instagram-reel-retention/SKILL.md) and turn the observations into a new edit with {by_name['Statur Video Post-Mortem']}.",
               f"- **Test two posting times.** Select candidate slots with {by_name['Insta Pack Posting Times']}. Convert the chart dates with [Insights Clock](skills/instagram-insights-clock/SKILL.md). Use {by_name['Subclip Social Insights']} to confirm when posts went live and record results at the same age.",
               f"- **Help viewers find the next episode.** Plan with {by_name['Ootto Series Planner']}. Collect published links in [Reel Series Index](skills/instagram-reel-series-index/SKILL.md) and choose a profile link with {by_name['WoopSocial Bio Traffic']}.",
               f"- **Review the posts after a breakout.** Check the before and after medians with [Reel Baseline](skills/instagram-reel-baseline/SKILL.md). Inspect typical examples with {by_name['Ootto Reel Analyzer']}. Plan the next test using [Trial Checkpoints](skills/instagram-trial-checkpoints/SKILL.md).",
               f"- **Check a resource link on a Reel.** Plan the keyword with {by_name['CommentKeyword CTA']}. For Manychat, check a newly published trial with {by_name['Manychat Trial Trigger']}. Compare the promised links and message records with [Comment DM Audit](skills/instagram-comment-dm-audit/SKILL.md).",
               f"- **Report a creator partnership.** Agree on metrics with {by_name['Ootto Partnership Review']}. Check the source reports with {by_name['Instagram Insights Verifier']}. Reconcile shared posts with [Collab Report](skills/instagram-collab-report/SKILL.md).",
               f"- **Compare two openings.** Plan a test with {by_name['Setor Reels']}. Check both files with [Reel Variant Check](skills/instagram-reel-variant-check/SKILL.md). Record each snapshot with [Trial Checkpoints](skills/instagram-trial-checkpoints/SKILL.md) and use [Trial Hook Review](skills/instagram-trial-hook-review/SKILL.md) to decide what to retest.",
               f"- **Choose an older Reel to retest.** Find your source clip with [Reel Archive](skills/instagram-reel-archive/SKILL.md). Compare verified performance snapshots with [Reel Retest](skills/instagram-reel-retest/SKILL.md). Revise the opening with {by_name['Kirocut Trial Reels']}, check the exports with [Reel Variant Check](skills/instagram-reel-variant-check/SKILL.md) and plan observations with [Trial Checkpoints](skills/instagram-trial-checkpoints/SKILL.md).",
               "- **Review a trial after sharing.** Keep the last trial count and first everyone count for the same Reel. Use [Trial Share Review](skills/instagram-trial-share-review/SKILL.md) to see how much growth can be placed after the switch.",
               f"- **Split a long Story.** Use [Story Split](skills/instagram-story-split/SKILL.md) to preview the joins and export numbered parts. Choose a follow-up question with {by_name['Crewm8 Story Poll']} and plan interactive frames with {by_name['Uplika Story Planner']}.",
               f"- **Find a saved reference.** Search private export files with [Saved Library](skills/instagram-saved-library/SKILL.md). Check a tutorial with {by_name['Reel Triage']} or turn selected ideas into Obsidian notes with {by_name['Reels Wiki']}.",
               f"- **Trace a Story link.** Plan each placement with {by_name['Otto Story Sequence']}. Use [Instagram Link Audit](skills/instagram-link-audit/SKILL.md) to distinguish Story stickers from bio links. For a sponsor campaign, review link and code overlap with {by_name['Creator Campaign Tracking']}.",
               f"- **Split a continuous design.** Use {by_name['Photoshop Carousel Split']} for a prepared Photoshop document or [Panorama Carousel](skills/instagram-panorama-carousel/SKILL.md) for one exported image. Inspect the joins before attaching [slide descriptions](skills/instagram-carousel-alt-text/SKILL.md).",
               "- **Edit a bilingual Reel.** Combine existing timed tracks with [Bilingual Reel](skills/instagram-bilingual-reel/SKILL.md). Check one-language segments against the dialogue. Measure the merged track in your chosen typeface with [Reel Subtitle Check](skills/instagram-reel-subtitle-check/SKILL.md).",
               f"- **Deliver a sponsored Reel.** Confirm the requested cuts with {by_name['Creator Brief Generator']}. Draft opening options with {by_name['Ad Maker']}. Check the completed exports and prepare the archive with [Reel Delivery](skills/instagram-reel-delivery/SKILL.md).",
               f"- **Check the sound of a Reel.** Map the music and voice with {by_name['Reel Sound Brief']}. After editing, use [Reel Audio](skills/instagram-reel-audio/SKILL.md) to preview channel loss, then check your delivery file with {by_name['FFmpeg Reel Export']}.",
               f"- **Review a Story sequence.** Plan frames with {by_name['Otto Story Sequence']}. Save accounts reached for each frame at the same age. [Story Reach](skills/instagram-story-reach/SKILL.md) shows what you can report when the final frame reaches more accounts than the opener.",
               f"- **Describe a carousel.** Draft a short alternative and a longer chart explanation with {by_name['Image Descriptions']}. Check the final sequence with [Carousel Alt Text](skills/instagram-carousel-alt-text/SKILL.md), then compare the descriptions with the photos in the posting interface.",
               f"- **Test a new opening.** Draft two lines with {by_name['Instagram Reels Hooks']}. Cut alternate versions in {by_name['Edits Variants']} or use {by_name['Trial Reels en español']} for title overlays. Publish trials manually, then compare the same metric at the same elapsed age with {by_name['Reel Scorecard']}.",
               f"- **Check a carousel before posting.** Draft slide copy with {by_name['Genfeed Instagram Carousel']}. Use {by_name['IG Card Generator']} for a Traditional Chinese deck, then check the exported files with {by_name['Social Media Image Sizes']}.",
               f"- **Review an account.** Start with screenshots in {by_name['Growth Audit']} or use the connected {by_name['SocialGrow Weekly Report']}. Check timing against your own exports with {by_name['Best Time']}.",
               '## Browse by task',
               nav(['Collections']+CATEGORIES),f'For testing edits with non-followers, browse [Awesome Trial Reels Skills]({TRIAL}).',
               '## Collections',f'{len(collections)} starting points for exploring a whole suite. The individual count above excludes collections.',
               '\n'.join(f"- **{source(r)}** — {r['summary']} {r['author']}." for r in collections)]
        for title in CATEGORIES:
            group=[r for r in skills if r['wide_category']==title]
            if group: parts.extend(['## '+title,entries(group)])
    else:
        parts=['# Awesome Trial Reels Skills',
               'Choose a meaningful change to an existing Reel, publish it as a trial and decide what deserves a second cut. The links go directly to the people who wrote the skills.',
               f"**Start with your next step** · Make variants with {by_name['OpenGrowth Trial Reels']} · Publish through {by_name['Trial Post']} · Compare hooks with {by_name['Reel Scorecard']}.",
               nav(['Trial-native skills','Trial-aware skills','Supporting skills','Workflow','Platform references']),
               f"**{levels['native']} trial-native · {levels['aware']} trial-aware · {levels['supporting']} supporting.** For profiles, Stories and carousels, see [Awesome Instagram Skills]({WIDE}).",
               '## Trial-native skills','These sources implement a trial setting, create specifically designed trial variants, or make decisions from trial observations. Choose by the stage you need.']
        for stage in STAGES:
            group=[r for r in skills if r['trial_level']=='native' and r['trial_stage']==stage]
            if group:parts.extend(['### '+stage,entries(group,True)])
        parts.extend(['## Trial-aware skills','Broader skills with an explicit trial-testing step in their instructions.',entries([r for r in skills if r['trial_level']=='aware'],True),
                      '## Supporting skills','Use these for one step. For a trial publication use a source in the trial-native section.'])
        for stage in STAGES:
            group=[r for r in skills if r['trial_level']=='supporting' and r['trial_stage']==stage]
            if group:parts.extend(['### '+stage+' — supporting',entries(group,True)])
        parts.extend(['## Workflow',
            '1. **Check eligibility.** Look for the Trial option on the intended account. Choose a question a cold audience can answer, such as whether the opening shot makes the action clear.\n'
            '2. **Choose the source.** Use footage you own or have permission to edit. Keep a baseline export and note the source timecodes.\n'
            '3. **Change one thing.** For a hook test, keep the body, duration, sound and caption fixed. Give each version an ID before exporting. Watch the transition into the shared body.\n'
            '4. **Confirm trial mode.** Check the destination and choose manual or automatic sharing deliberately. Record the post ID, time and requested mode. A provider receipt alone cannot tell you that Instagram later shared it with followers.\n'
            '5. **Compare like with like.** Take both measurements at the same elapsed age and from the same source. Record views, watch time and the metric you chose in advance. Leave missing values blank.\n'
            '6. **Decide and repeat.** Check actual status in Instagram. If one opening merits a wider release, use the account’s sharing controls. Carry the winning idea into another owned clip and see whether the observation repeats.',
            '## Platform references',f'[Meta’s introduction to Trial Reels]({META}) explains non-follower distribution and sharing with everyone. [Zernio’s Instagram documentation](https://docs.zernio.com/platforms/instagram) covers account and connector prerequisites. Both are platform references.'])
    parts.extend(['## About this directory',
        f'Last source review **{checked}**. Entries link to the reviewed upstream revision and setup instructions. Review covered source and documentation. Installation, connector charges and live publishing were not tested. See the [catalog evidence](data/directory.json) and [selection and update process](CONTRIBUTING.md).',
        f'Maintained by [ReelTrials](https://reeltrials.com/), which develops Trial Reels automation.'])
    return '\n\n'.join(parts)+'\n'

def check_downloads(rows, text):
    sections = text.split('\n### ')[1:]
    by_name = {section.splitlines()[0]: section for section in sections}
    skills = [r for r in rows if r['kind'] == 'agent-skill']
    if len(sections) != len(skills) or len(by_name) != len(sections):
        raise ValueError('Download index count or headings differ from catalog')
    for row in skills:
        section = by_name.get(row['name'], '')
        archive = f"https://codeload.github.com/{row['repo']}/zip/{row['evidence']['pinned_ref']}"
        for link in [row['source_url'], archive, row.get('license_url')]:
            if link and f'({link})' not in section:
                raise ValueError('Missing pinned download reference for ' + row['name'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    data=json.loads((root/'data/directory.json').read_text())
    result=render(data['records'],data['view'])
    if data['view'] == 'wide':
        check_downloads(data['records'], (root/'examples/downloads.md').read_text())
    file=root/'README.md'
    if args.write:file.write_text(result)
    elif file.read_text()!=result:raise SystemExit('README differs from the reviewed catalog')
    print('Validated',len(data['records']),'reviewed records and README')
if __name__=='__main__':main()
