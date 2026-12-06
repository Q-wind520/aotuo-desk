import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const candidates = [
  path.resolve(".venv/bin/python"),
  path.resolve(".venv/Scripts/python.exe"),
  "python3",
  "python",
];
const python = candidates.find((c) => {
  if (c.includes("/") || c.includes("\\")) return fs.existsSync(c);
  const probe = spawnSync(c, ["--version"], { stdio: "ignore" });
  return probe.status === 0;
});
if (!python) {
  console.error("python interpreter not found");
  process.exit(1);
}
const run = (args, cwd) => {
  const result = spawnSync(python, args, { cwd, stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
};
run(["-m", "PyInstaller", "--noconfirm", "--distpath", "dist", "--workpath", "build", "pyinstaller.spec"], "backend");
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
