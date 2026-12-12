# Suggest a resource

Open the **Suggest a skill** issue form. Link to the original instruction file and the author’s setup guide. Describe one Instagram task, required services, account permissions and any costs you know about. Disclose your relationship to the project. For Trial Reels, point to the exact step that prepares variants, requests trial distribution or interprets trial results.

## How submissions become listings

1. An editor reads the upstream instructions, installation notes and license at a pinned revision. Skills with a useful documented Instagram workflow can be listed without a runtime test. Docs, prompts, connectors and collections have separate roles.
2. We trace forks and bundled copies to the original author. A fork-specific capability can earn a separate entry. Third-party content stays upstream under its own terms. We decline copied catalogs, unapproved scraping, artificial engagement and duplicate-post evasion.
3. The maintainer updates the shared reviewed catalog and regenerates each applicable view in a pull request. CI checks the data and the exact README projection. To check a public checkout locally, use `python3 scripts/directory.py`. To regenerate a proposed projection, use `python3 scripts/directory.py --write`.
4. The weekly upstream review compares source blobs on the current default branches and looks for new source repositories. Its JSON queue is for editors. A changed file, a missing page or a transient access error requires review before an entry changes. Run `python3 scripts/recheck.py` for the same report. A source change stays pinned until reviewed.

Suggest removals or corrections through Issues. Include the affected URL and what changed. A maintainer reviews both directories when a shared source changes. Use the private contact route in SECURITY.md for sensitive reports.

## Releases outside GitHub

Search public directories, publisher sites and community write-ups for leads. Trace each result to the original instruction file. Treat mirrors, marketplace cards and installation guides as additional ways to find an existing skill. Record a new entry only for a distinct workflow with a verifiable source.

For ClawHub, review a specific release and its instructions. Record the publisher, permissions, manifest license, version and both file digests in `data/clawhub.json`. Flag conflicting version labels in the requirements. Run `python3 scripts/clawhub.py --live --write` to check each release against its manifest, compare its content with GitHub records and regenerate the guide. The weekly GitHub scan covers GitHub sources only. Run the live registry check separately when reviewing releases.

## Shared skill names

For each GitHub skill and unflagged ClawHub release, record the exact top-level `name` from the reviewed SKILL.md in `declared_name`. Recheck this field against the source whenever a version changes. Package names and folder names can differ. Keep distinct implementations if each solves a different task. Use distinct display labels and explain each choice.

Run `python3 scripts/skill_names.py --write` to refresh the [comparison](examples/shared-names.md) after updating the catalog or local skills. Run `node check.mjs` to validate the published views offline. This check verifies the projection against recorded metadata. It does not fetch upstream files.

## Original skills

Original skills live in `skills/<name>/`. Keep them separate from the third-party catalog. Each folder must work when copied on its own. Include only the instructions, helpers and assets needed at runtime. Use synthetic inputs for tests. Run `python3 -B -m unittest discover -s tests` with Python 3.10+ and Pillow 10.1+. Install FFmpeg with libx264, AAC and ffprobe to include the video integration test.
