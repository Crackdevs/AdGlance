import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
process.chdir(path.dirname(fileURLToPath(import.meta.url)));
fs.mkdirSync("web/fonts", { recursive: true });
fs.mkdirSync("credits", { recursive: true });
for (const n of ["geist", "geist-mono"]) {
  const prefix = "node_modules/@fontsource-variable/" + n;
  fs.copyFileSync(prefix + "/LICENSE", "credits/" + n + ".txt");
  for (const subset of ["latin", "latin-ext"])
    fs.copyFileSync(
      prefix + "/files/" + n + "-" + subset + "-wght-normal.woff2",
      "web/fonts/" + n + "-" + subset + ".woff2",
    );
}
for (const mod of ["lucide-react", "react", "react-dom", "scheduler"])
  fs.copyFileSync(
    "node_modules/" + mod + "/LICENSE",
    "credits/" + mod + ".txt",
  );
await build({
  external: ["*.woff2"],
  entryPoints: ["src/main.jsx"],
  bundle: true,
  format: "esm",
  minify: true,
  outfile: "web/studio.js",
  jsx: "automatic",
  target: "es2022",
  legalComments: "eof",
});
