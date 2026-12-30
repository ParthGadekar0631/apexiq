import { build } from "esbuild";
import { readFileSync, writeFileSync } from "node:fs";
const target =
  ["m5", "m6", "m7", "m8", "m9", "m10", "m11", "m12", "m13", "m14"].find(
    (name) => process.argv.includes("--" + name),
  ) ?? "m5";
const data = JSON.parse(
  readFileSync(
    "dist/" + (target === "m5" ? "replay" : target) + ".json",
    "utf8",
  ),
);
if (data.version !== Number(target.slice(1)) - 4)
  throw Error("Replay version does not match build target");
const result = await build({
  entryPoints: [["m13", "m14"].includes(target) ? "stint.tsx" : "app.tsx"],
  bundle: true,
  minify: true,
  write: false,
  legalComments: "inline",
  define: { "process.env.NODE_ENV": '"production"' },
});
writeFileSync(
  "dist/" + (target === "m5" ? "index" : target) + ".html",
  `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,"><title>ApexIQ • Monza replay</title><style>${readFileSync(["m13", "m14"].includes(target) ? "stint.css" : "style.css")}</style><div id="root"></div>${["m10", "m11", "m12", "m13", "m14"].includes(target) ? `<script type="application/json" id="formula" ${["m11", "m12", "m13", "m14"].includes(target) ? "data-detail" : ""}>${readFileSync(["m11", "m12", "m13", "m14"].includes(target) ? "dist/formula11.json" : "dist/formula.json")}</script>` : ""}<script type="application/json" id="data">${JSON.stringify(data).replaceAll("<", "\\u003c")}</script><script>${result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script")}</script></html>`,
);
