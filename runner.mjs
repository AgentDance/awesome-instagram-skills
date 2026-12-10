// Shared by the browser, CLI and portable repository previews.
function fail(reason) { throw new Error(reason); }

function label(value, name, limit = 180) {
  if (typeof value !== "string" || !value.trim() || value.length > limit) fail("Invalid " + name);
  return value.trim();
}

function number(value, min, max, name) {
  if (!Number.isFinite(value) || value < min || value > max) fail("Invalid " + name);
  return value;
}

function list(values, min, max, name) {
  if (!Array.isArray(values) || values.length < min || values.length > max) fail("Invalid " + name);
  return values;
}

function orderedClips(rows, duration) {
  let previousEnd = 0;
  const ids = new Set();
  return list(rows, 2, 30, "clips").map(row => {
    const id = label(row?.id, "clip ID", 48);
    const start = number(row.start, previousEnd, duration, "clip start");
    const end = number(row.end, start, duration, "clip end");
    if (end === start || ids.has(id)) fail("Clips require positive duration and unique IDs");
    if (!["hook", "body", "proof", "cta"].includes(row.role)) fail("Unknown clip role");
    previousEnd = end;
    ids.add(id);
    return { id, start, end, role: row.role };
  });
}

function planEdits(input) {
  const goal = label(input.goal, "goal", 500);
  const duration = number(input.duration, 0.001, 600, "duration");
  const baseline = orderedClips(input.clips, duration);
  const alternatives = [];
  for (const role of ["proof", "hook", "body"]) {
    const lead = baseline.find(clip => clip.role === role);
    if (!lead || lead === baseline[0]) continue;
    const sequence = [lead, ...baseline.filter(clip => clip !== lead)];
    const length = sequence.reduce((total, clip) => total + clip.end - clip.start, 0);
    alternatives.push({ lead: role, sequence, duration_sec: Number(length.toFixed(3)) });
  }
  if (!alternatives.length) fail("Add a proof, hook or body clip after the opening with a different role to plan another edit");
  return { goal, baseline, alternatives, note: "Watch each transition for continuity and check that every claim keeps its original meaning." };
}

function draftHooks(input) {
  const topic = label(input.topic, "topic", 120);
  const message = label(input.message, "message");
  const proof = label(input.proof, "proof");
  return { drafts: [
    { framing: "question", hook: "How do you approach " + topic + "?", visual: proof },
    { framing: "proof-led", hook: "Here is the example: " + proof, visual: proof },
    { framing: "direct", hook: "How to " + message, visual: proof }
  ], note: "Review wording against your source and keep the body, caption and audio fixed during the opening test." };
}

function worksheet(input) {
  const baseline_id = label(input.baseline_id, "baseline ID", 60);
  const variant_ids = list(input.variant_ids, 1, 5, "variant IDs").map(id => label(id, "variant ID", 60));
  const ids = [baseline_id, ...variant_ids];
  if (new Set(ids).size !== ids.length) fail("Baseline and variant IDs must be distinct");
  const { variable } = input;
  if (!["hook", "edit", "caption", "cta"].includes(variable)) fail("Choose one supported variable");
  const metric = label(input.metric, "metric", 80);
  const hours = list(input.observe_hours, 1, 10, "observation hours");
  hours.forEach((hour, index) => {
    number(hour, 1, 720, "observation hour");
    if (!Number.isInteger(hour) || (index && hour <= hours[index-1])) fail("Hours must be ascending unique integers");
  });
  return { baseline_id, variant_ids, variable, metric, observations: ids.flatMap(id =>
    hours.map(after_hours => ({ id, after_hours, value: null, source: null }))),
    note: "Record each value with its source at the specified elapsed age. Verify trial status in Instagram." };
}

function timecode(milliseconds) {
  const seconds = Math.floor(milliseconds / 1000);
  return [Math.floor(seconds/3600), Math.floor(seconds/60)%60, seconds%60]
    .map(part => String(part).padStart(2, "0")).join(":") + "," + String(milliseconds%1000).padStart(3, "0");
}

function captionTiming(input) {
  let end = 0;
  const cues = list(input.segments, 1, 25, "segments").map((segment, index) => {
    const start_ms = number(segment?.start_ms, end, 600000, "cue start");
    const end_ms = number(segment.end_ms, start_ms + 1, 600000, "cue end");
    if (![start_ms,end_ms].every(Number.isInteger)) fail("Use integer milliseconds");
    const text = label(segment.text, "subtitle", 160).replace(/\s+/g, " ");
    end = end_ms;
    return { number: index + 1, start_ms, end_ms, text };
  });
  return { cues, srt: cues.map(cue =>
    cue.number + "\n" + timecode(cue.start_ms) + " --> " + timecode(cue.end_ms) + "\n" + cue.text
  ).join("\n\n") + "\n", note: "Check the timing, line breaks and contrast against the final edit." };
}

function carousel(input) {
  const cover = label(input.cover, "cover", 90);
  const steps = list(input.steps, 2, 8, "steps").map(step => label(step, "step", 180));
  if (new Set(steps).size !== steps.length) fail("Each step must add distinct information");
  const takeaway = label(input.takeaway, "takeaway", 140);
  const slides = [cover, ...steps, takeaway].map((text, index) => ({
    number: index + 1, role: index === 0 ? "cover" : index === steps.length+1 ? "takeaway" : "step", text
  }));
  return { slides, note: "Check each step against the source and review the cover at phone size." };
}

const handlers = new Map([
  ["trial-reel-repurpose-planner", planEdits], ["trial-reel-hook-variants", draftHooks],
  ["trial-reels-experiment-log", worksheet], ["reel-caption-timing", captionTiming],
  ["carousel-slide-outline", carousel]
]);

export function runSkill(id, input) {
  const handler = handlers.get(id);
  if (!handler) fail("Unknown skill");
  if (!input || typeof input !== "object" || input.owned !== true) fail("Confirm authorized reuse");
  if (JSON.stringify(input).length > 8000) fail("Input exceeds 8000 characters");
  const result = handler(input);
  if (JSON.stringify(result).length > 12000) fail("Output exceeds 12000 characters. Use fewer rows.");
  return result;
}
