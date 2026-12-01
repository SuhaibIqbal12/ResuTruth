import { cp, mkdir } from "node:fs/promises";
import { join } from "node:path";
const source = join(process.cwd(), "node_modules/pdfjs-dist");
const dest = join(process.cwd(), "public/pdf-assets");
await mkdir(dest, { recursive: true });
await cp(join(source, "LICENSE"), join(dest, "LICENSE"));
await cp(
  join(source, "build/pdf.worker.min.mjs"),
  join(dest, "pdf.worker.min.mjs"),
);
for (const directory of ["cmaps", "standard_fonts", "wasm"]) {
  await cp(join(source, directory), join(dest, directory), { recursive: true });
}
