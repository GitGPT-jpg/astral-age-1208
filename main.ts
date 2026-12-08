import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const out = join(outDir, "entry.png");
const sheet = join(here, "keyframes.jpg");

mkdirSync(outDir, { recursive: true });
copyFileSync(sheet, out);
console.log(out);
