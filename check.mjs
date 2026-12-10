import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
execFileSync("python3", [fileURLToPath(new URL("./scripts/directory.py", import.meta.url))], { stdio: "inherit" });
if (process.env.GITHUB_ACTIONS === "true") process.exit(0);
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {runSkill} from "./runner.mjs";

const read = file => readFileSync(new URL(file, import.meta.url), "utf8");
const items = JSON.parse(read("data/catalog.json"));
const seen = new Set(), shortIds = new Set();
for (const item of items) {
  assert.match(item.id, /^[a-z0-9]+(?:-[a-z0-9]+)*$/);
  assert.match(item.shortId, /^RT[0-9]{2,}$/);
  assert.ok(!seen.has(item.id) && !shortIds.has(item.shortId), "Duplicate ID");
  seen.add(item.id);
  shortIds.add(item.shortId);
  assert.ok(["trial","adjacent","broad"].includes(item.scope), "Invalid scope");
  assert.match(item.version, /^\d+\.\d+\.\d+$/);
  assert.equal(item.distribution, "owned");
  assert.equal(item.author, "ReelTrials");
  assert.equal(item.kind, "skill");
  assert.equal(item.seo_policy, "noindex");
  assert.equal(item.source_path, "skills/" + item.id + "/SKILL.md");
  assert.equal(item.license, "MIT");
  assert.equal(item.evidence, "skills/" + item.id + "/cases.json");
  const markdown = read(item.source_path);
  assert.ok(markdown.startsWith("---\nname: " + item.id + "\ndescription: "));
  const cases = JSON.parse(read(item.evidence));
  assert.ok(cases.filter(test => !test.error).length >= 2 && cases.some(test => test.error));
  const goodInputs = new Set();
  for (const test of cases) {
    if (test.error) assert.throws(() => runSkill(item.id, test.input));
    else {
      const result = runSkill(item.id, test.input);
      assert.ok(Object.keys(test.expect).length);
      for (const [key, value] of Object.entries(test.expect)) {
        assert.deepEqual(key.split(".").reduce((data, part) => data[part], result), value);
      }
      goodInputs.add(JSON.stringify(test.input));
    }
  }
  assert.ok(goodInputs.size >= 2);
  const sample = JSON.parse(read("skills/" + item.id + "/sample.json"));
  assert.deepEqual(cases.find(test => test.name === "sample").input, sample);
  if (Object.hasOwn(item, "output")) {
    assert.deepEqual(item.sample, sample);
    assert.deepEqual(item.output, runSkill(item.id, sample));
  }
  const hash = createHash("sha256").update(read("runner.mjs")).update(markdown).update(read(item.evidence)).digest("hex");
  console.log(JSON.stringify({id:item.id,version:item.version,cases:cases.length,fixture_sha256:hash}));
}
assert.throws(() => runSkill("unknown", {owned:true}));
