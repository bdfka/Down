import { existsSync, readFileSync } from "node:fs";

const htmlFiles = [
  "index.html",
  "mobile.html",
  "messenger.html",
  "admin.html",
  "bot-miniapp.html",
  "shop.html",
  "stickers.html",
  "giveaway.html",
  "casino.html",
  "ios.html",
  "portable/desktop.html"
];

let failed = false;
let checked = 0;

for (const file of htmlFiles) {
  if (!existsSync(file)) {
    console.error(`Missing HTML file: ${file}`);
    failed = true;
    continue;
  }

  const source = readFileSync(file, "utf8");
  const blocks = [...source.matchAll(/<script\\b([^>]*)>([\\s\\S]*?)<\\/script\\s*>/gi)];
  for (let i = 0; i < blocks.length; i++) {
    const [, attrs, code] = blocks[i];
    if (/\\bsrc\\s*=/.test(attrs)) continue;
    if (/\\btype\\s*=\\s*["'](?:application\\/ld\\+json|application\\/json)["']/i.test(attrs)) continue;
    try {
      new Function(code);
      checked++;
    } catch (error) {
      console.error(`${file}: inline script #${i + 1}: ${error.message}`);
      failed = true;
    }
  }
}

for (const file of ["sw.js"]) {
  if (!existsSync(file)) continue;
  try {
    new Function(readFileSync(file, "utf8"));
    checked++;
  } catch (error) {
    console.error(`${file}: ${error.message}`);
    failed = true;
  }
}

if (failed) process.exit(1);
console.log(`JavaScript syntax check passed: ${checked} inline/service-worker scripts.`);
