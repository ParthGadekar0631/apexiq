import { build } from "esbuild";
import { readFileSync, writeFileSync } from "node:fs";
const m8 = process.argv.includes("--m8");
const m7 = process.argv.includes("--m7");
const m6 = process.argv.includes("--m6");
const data = JSON.parse(
  readFileSync(
    m8
      ? "dist/m8.json"
      : m7
        ? "dist/m7.json"
        : m6
          ? "dist/m6.json"
          : "dist/replay.json",
    "utf8",
  ),
);
if (data.version !== (m8 ? 4 : m7 ? 3 : m6 ? 2 : 1))
  throw Error("Replay version does not match build target");
const result = await build({
  entryPoints: ["app.tsx"],
  bundle: true,
  minify: true,
  write: false,
  legalComments: "inline",
  define: { "process.env.NODE_ENV": '"production"' },
});
writeFileSync(
  m8
    ? "dist/m8.html"
    : m7
      ? "dist/m7.html"
      : m6
        ? "dist/m6.html"
        : "dist/index.html",
  `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,"><title>ApexIQ • Monza replay</title><style>${readFileSync("style.css")}</style><div id="root"></div><script type="application/json" id="data">${JSON.stringify(data).replaceAll("<", "\\u003c")}</script><script>${result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script")}</script></html>`,
);
