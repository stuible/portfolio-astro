import type { AstroIntegration } from "astro";
import { createHash } from "node:crypto";
import { glob, readFile, unlink, writeFile } from "node:fs/promises";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";
import { decodeHTML } from "entities";
import subsetFont from "subset-font";

export default function subsetFonts(): AstroIntegration {
  return {
    name: "subset-graphik",
    hooks: {
      "astro:build:done": async ({ dir }) => {
        const root = fileURLToPath(dir);
        const pages = new Map<string, string>();
        // Keep printable ASCII for interactive UI.
        const chars = new Set(
          Array.from({ length: 95 }, (_, i) => String.fromCharCode(i + 32))
        );
        for await (const file of glob("**/*.html", { cwd: root })) {
          const path = join(root, file);
          const html = await readFile(path, "utf8");
          pages.set(path, html);
          // Include attributes (alt text, tooltips) and build-time API content.
          for (const char of decodeHTML(html)) chars.add(char);
        }
        const text = [...chars].join("");
        const glyphs = text + text.toUpperCase() + text.toLowerCase();

        // Astro inlines the @font-face rules into each page. Update their
        // URLs to match the final bytes cached by Netlify.
        for await (const file of glob("_astro/Graphik-*.woff2", {
          cwd: root,
        })) {
          const asset = "_astro/" + basename(file);
          const path = join(root, file);
          const font = await subsetFont(await readFile(path), glyphs, {
            targetFormat: "woff2",
          });
          const hash = createHash("sha256")
            .update(font)
            .digest("hex")
            .slice(0, 16);
          const next = asset.replace(/\.[^.]+\.woff2$/, `.${hash}.woff2`);
          if (asset === next) continue;
          await writeFile(join(root, next), font);
          for (const [page, html] of pages) {
            pages.set(page, html.replaceAll(asset, next));
          }
          await unlink(path);
        }
        for (const [page, html] of pages) await writeFile(page, html);
      },
    },
  };
}
