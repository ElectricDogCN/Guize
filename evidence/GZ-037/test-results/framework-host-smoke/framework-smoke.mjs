import { mkdtemp, readFile, realpath, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

const dependencies = resolve(process.argv[2]);
const library = resolve("player/src/player.js");
const { build } = await import(pathToFileURL(join(dependencies, "vite", "dist", "node", "index.js")));
const scratchRoot = await realpath(tmpdir());
const prefix = "guize-player-frameworks-";
const target = await mkdtemp(join(scratchRoot, prefix));
const packageInfo = async name => JSON.parse(await readFile(join(dependencies, name, "package.json"), "utf8"));
const versions = Object.fromEntries(await Promise.all(
  ["react", "react-dom", "vue", "vite"].map(async name => [name, (await packageInfo(name)).version]),
));
try {
  await writeFile(join(target, "index.html"), '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Guize 播放器框架联试</title><main id="react"></main><main id="vue"></main><script type="module" src="./bootstrap.js"></script></html>\n');
  await writeFile(join(target, "bootstrap.js"), `
import React from "react";
import { createRoot } from "react-dom/client";
import { createApp, h } from "vue";
import { registerGuizePlayer } from "guize-player-module";
registerGuizePlayer();
const react = createRoot(document.getElementById("react"));
const vue = createApp({ render: () => h("guize-player") });
react.render(React.createElement("guize-player"));
vue.mount("#vue");
window.playerHosts = { react, vue };
`);
  await build({
    root: target,
    configFile: false,
    logLevel: "silent",
    resolve: {
      alias: {
        "react-dom/client": join(dependencies, "react-dom", "client.js"),
        react: join(dependencies, "react", "index.js"),
        vue: join(dependencies, "vue", "dist", "vue.esm-browser.prod.js"),
        "guize-player-module": library,
      },
    },
  });
  const test = spawnSync("python", ["-B", "framework-smoke.py", join(target, "dist"), JSON.stringify(versions)], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "inherit"],
    timeout: 30000,
  });
  if (test.error) throw test.error;
  if (test.status !== 0) throw new Error(`Browser host checks failed with status ${test.status}`);
  await writeFile("framework-smoke-result.json", test.stdout);
  process.stdout.write(test.stdout);
} finally {
  const verifiedTarget = await realpath(target);
  if (dirname(verifiedTarget) !== scratchRoot || !basename(verifiedTarget).startsWith(prefix)) {
    throw new Error("Unexpected framework fixture directory");
  }
  await rm(verifiedTarget, { recursive: true, force: true });
}
