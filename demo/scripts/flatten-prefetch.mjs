// Next.js writes the route-segment prefetch files of a static export into folders
// (`gyms/__next.!KGFwcCk/gyms/__PAGE__.txt`), while the browser asks for one flat file name
// (`gyms/__next.!KGFwcCk.gyms.__PAGE__.txt`). Plain static hosts answer those requests with 404, which makes
// navigation slower. This writes a flat copy next to each folder, so any static host serves them.
import { copyFileSync, readdirSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

const OUT = "out";
let copied = 0;

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

function walk(dir) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (!statSync(path).isDirectory()) continue;
    if (name.startsWith("__next.")) {
      for (const file of files(path)) {
        const flat = [name, ...relative(path, file).split(sep)].join(".");
        copyFileSync(file, join(dir, flat));
        copied += 1;
      }
    } else walk(path);
  }
}

walk(OUT);
console.log(`flatten-prefetch: wrote ${copied} prefetch file(s)`);
