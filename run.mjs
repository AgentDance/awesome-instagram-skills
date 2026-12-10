import {readFileSync,statSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";
import {runSkill} from "./runner.mjs";

const root = path.dirname(fileURLToPath(import.meta.url));
const [id, inputPath] = process.argv.slice(2);
try {
  const ids = JSON.parse(readFileSync(path.join(root, "data/catalog.json"))).map(item => item.id);
  if (!ids.includes(id)) throw new Error("Choose a skill from " + ids.join(", "));
  const file = inputPath || path.join(root, "skills", id, "sample.json");
  if (!statSync(file).isFile() || statSync(file).size > 32000) throw new Error("Expected a small JSON file");
  console.log(JSON.stringify(runSkill(id, JSON.parse(readFileSync(file, "utf8"))), null, 2));
} catch (err) {
  console.error(err.message);
  process.exitCode = 1;
}
