import { readFileSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";
import type { Plugin } from "vite";

const read = (file: string) => readFileSync(file, "utf8").trim();

// Exact versions only. Recheck upstream notices when any of these change.
const supplements: Record<string, string> = {
  "@uiw/codemirror-extensions-basic-setup@4.25.11":
    "browser/react-codemirror.txt",
  "@uiw/codemirror-theme-github@4.25.11": "browser/react-codemirror.txt",
  "@uiw/codemirror-themes@4.25.11": "browser/react-codemirror.txt",
  "@uiw/react-codemirror@4.25.11": "browser/react-codemirror.txt",
  "@uiw/react-markdown-preview@5.2.1": "browser/uiw-markdown.txt",
  "@uiw/react-md-editor@4.1.1": "browser/uiw-markdown.txt",
  "boolbase@1.0.0": "browser/boolbase.txt",
  "format@0.2.2": "browser/format.txt",
  "remark-github-blockquote-alert@1.3.1":
    "browser/remark-github-blockquote-alert.txt",
  "short-unique-id@5.3.2": "Apache-2.0.txt",
  "toggle-selection@1.0.6": "browser/toggle-selection.txt",
};

// Some dependencies (notably ApiDOM) distribute LICENSES/ and NOTICE
// instead of a single LICENSE file. Preserve both, including nested texts.
function licenseFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true })
    .filter((entry) =>
      /^(licen[cs]es?|notice|copying)([.-]|$)/i.test(entry.name),
    )
    .flatMap((entry) => {
      const file = join(dir, entry.name);
      if (entry.isFile()) return [file];
      if (!entry.isDirectory()) return [];
      return readdirSync(file, { withFileTypes: true })
        .filter((item) => item.isFile() && item.name.endsWith(".txt"))
        .map((item) => join(file, item.name));
    })
    .sort();
}

export function browserLicenses(font: string): Plugin {
  return {
    name: "tx-bootstrap-licenses",
    apply: "build",
    generateBundle(_, bundle) {
      const root = resolve(import.meta.dirname, "..");
      // CSS-only imports such as fonts do not appear in JavaScript chunks.
      const dirs = new Set([join(root, "node_modules", font)]);
      for (const chunk of Object.values(bundle)) {
        if (chunk.type !== "chunk") continue;
        for (const id of chunk.moduleIds) {
          const path = id.replaceAll("\\", "/").replace(/^\0/, "");
          const dir = path.match(
            /^(.+\/node_modules\/(?:@[^/]+\/)?[^/]+)\//,
          )?.[1];
          if (dir) dirs.add(dir);
        }
      }

      const packages: Record<string, number[]> = {};
      const texts = new Map<string, number>();
      for (const dir of [...dirs].sort()) {
        const { name, version, license } = JSON.parse(
          read(join(dir, "package.json")),
        );
        const key = name + "@" + version;
        // A bundled JS dependency can disappear from a runtime SBOM.
        if (/GPL/i.test(license ?? "")) {
          this.error(
            "Review source distribution for browser dependency " + key,
          );
        }
        const files = licenseFiles(dir);
        if (supplements[key])
          files.push(join(root, "licenses", supplements[key]));
        if (!files.some((file) => !/\/notice(\.|$)/i.test(file))) {
          this.error("Missing license for " + key);
        }
        packages[key] = files.map((file) => {
          const text = read(file);
          if (!text) this.error("Empty license for " + key);
          if (!texts.has(text)) texts.set(text, texts.size);
          return texts.get(text)!;
        });
      }
      this.emitFile({
        type: "asset",
        fileName: "licenses.json",
        source: JSON.stringify(
          {
            project: read(join(root, "LICENSE")),
            notice: read(join(root, "NOTICE.md")),
            thirdParty: read(join(root, "THIRD_PARTY_NOTICES.md")),
            upstream: read(join(root, "licenses/Tractus-X-NOTICE.txt")),
            edc: read(join(root, "licenses/EDC-NOTICE.txt")),
            catena: read(join(root, "licenses/Catena-X-NOTICE.txt")),
            apache: read(join(root, "licenses/Apache-2.0.txt")),
            attribution: read(join(root, "licenses/CC-BY-4.0.txt")),
            w3c: read(join(root, "licenses/W3C-2023.txt")),
            packages,
            texts: [...texts.keys()],
          },
          null,
          2,
        ),
      });
    },
  };
}
