import fs from "node:fs";
import path from "node:path";

const dist = path.resolve("backend/dist");
const out = path.join(dist, "sidecar");
const name = process.platform === "win32" ? "exam-sidecar.exe" : "exam-sidecar";
const source = path.join(dist, name);
if (!fs.existsSync(source)) {
  console.error(`sidecar binary missing: ${source}`);
  process.exit(1);
}
fs.mkdirSync(out, { recursive: true });
fs.copyFileSync(source, path.join(out, name));
console.log(`prepared ${path.join(out, name)}`);
