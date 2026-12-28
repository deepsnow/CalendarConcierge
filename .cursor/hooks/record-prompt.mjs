// Records each prompt and its response together in prompt-history/.
// Usage: node .cursor/hooks/record-prompt.mjs prompt|response   (hook JSON on stdin)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const TIME_ZONE = "America/New_York";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const historyDir = path.join(root, "prompt-history");

const PENDING = "_Waiting for response..._";
const RESPONSE_HEADING = "\n<!-- response -->\n## Response\n\n";

function parts(date) {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
    timeZoneName: "short",
  });
  return Object.fromEntries(fmt.formatToParts(date).map((p) => [p.type, p.value]));
}

function fileStamp(date) {
  const p = parts(date);
  return `${p.year}-${p.month}-${p.day}_${p.hour}-${p.minute}-${p.second}-${p.timeZoneName}`;
}

function readable(date) {
  const p = parts(date);
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second} ${p.timeZoneName}`;
}

function marker(input) {
  const conversation = String(input.conversation_id ?? "").replace(/[^\w.-]/g, "");
  const generation = String(input.generation_id ?? "").replace(/[^\w.-]/g, "");
  return { conversation, generation, tag: `<!-- conversation:${conversation} generation:${generation} -->` };
}

function records() {
  if (!fs.existsSync(historyDir)) return [];
  return fs
    .readdirSync(historyDir)
    .filter((name) => name.endsWith(".md"))
    .sort((a, b) => a.slice(0, -3).localeCompare(b.slice(0, -3), "en", { numeric: true }))
    .map((name) => path.join(historyDir, name));
}

function recordPrompt(input) {
  const prompt = typeof input.prompt === "string" ? input.prompt : "";
  if (!prompt.trim()) return;
  const { generation, tag } = marker(input);
  fs.mkdirSync(historyDir, { recursive: true });

  if (generation && records().some((file) => fs.readFileSync(file, "utf8").startsWith(tag))) return;

  const now = new Date();
  const attachments = Array.isArray(input.attachments)
    ? input.attachments.map((a) => a?.file_path).filter(Boolean)
    : [];
  const model = input.model_id || input.model;
  const meta = [`- Prompted: ${readable(now)}`];
  if (model) meta.push(`- Model: ${model}`);
  if (attachments.length) meta.push(`- Attachments: ${attachments.join(", ")}`);

  const body =
    `${tag}\n# Prompt record\n\n${meta.join("\n")}\n\n## Prompt\n\n${prompt.trimEnd()}\n` +
    `${RESPONSE_HEADING}${PENDING}\n`;

  const stamp = fileStamp(now);
  for (let i = 1; ; i++) {
    const name = i === 1 ? `${stamp}.md` : `${stamp}_${i}.md`;
    try {
      fs.writeFileSync(path.join(historyDir, name), body, { flag: "wx" });
      return;
    } catch (err) {
      if (err.code !== "EEXIST") throw err;
    }
  }
}

function findRecord(input) {
  const { conversation, generation, tag } = marker(input);
  const files = records().reverse();
  if (generation) {
    const exact = files.find((file) => fs.readFileSync(file, "utf8").startsWith(tag));
    if (exact) return exact;
  }
  if (!conversation) return undefined;
  // Fall back to the newest still-pending record from the same conversation.
  return files.find((file) => {
    const text = fs.readFileSync(file, "utf8");
    return text.startsWith(`<!-- conversation:${conversation} `) && text.endsWith(`${RESPONSE_HEADING}${PENDING}\n`);
  });
}

function recordResponse(input) {
  const response = typeof input.text === "string" ? input.text.trim() : "";
  if (!response) return;
  const file = findRecord(input);
  if (!file) return;

  const text = fs.readFileSync(file, "utf8");
  const at = text.indexOf(RESPONSE_HEADING);
  if (at < 0) return;
  const head = text.slice(0, at);
  const existing = text.slice(at + RESPONSE_HEADING.length).trim();

  // The agent may already have written the response itself before committing.
  if (head.includes("<!-- recorded-by:agent -->")) return;

  let next;
  if (existing === PENDING) next = response;
  else if (existing === response || existing.endsWith(`\n\n${response}`)) return;
  else next = `${existing}\n\n${response}`;

  fs.writeFileSync(file, `${head}${RESPONSE_HEADING}${next}\n`);
}

function main() {
  const mode = process.argv[2];
  try {
    const raw = fs.readFileSync(0, "utf8").replace(/^\uFEFF/, "");
    const input = JSON.parse(raw);
    if (mode === "prompt") recordPrompt(input);
    if (mode === "response") recordResponse(input);
  } catch (err) {
    process.stderr.write(`prompt-history: ${err.message}\n`);
  }
  process.stdout.write(mode === "prompt" ? '{"continue":true}\n' : "{}\n");
}

main();
