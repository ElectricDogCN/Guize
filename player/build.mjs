import { copyFile, mkdir } from "node:fs/promises";

const root = new URL("./", import.meta.url);
const output = new URL("dist/", root);

await mkdir(new URL("src/", output), { recursive: true });
for (const file of [
  "index.html", "media-worker.js", "src/player.js", "src/m1-page.js", "src/m1-plan.js", "src/m1-transport.js",
]) {
  await copyFile(new URL(file, root), new URL(file, output));
}
