#!/usr/bin/env node
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  existsSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const read = (file) => readFileSync(file, "utf8").trim();
const license = read("LICENSE");
const web = {
  "operator-console": ["@fontsource-variable/geist", "Geist-OFL.txt"],
  "participant-portal": ["@fontsource/roboto", "Roboto-OFL.txt"],
};

function checkServerPackages() {
  const { packages } = JSON.parse(read("package-lock.json"));
  for (const [dir, pkg] of Object.entries(packages)) {
    if (pkg.dev || pkg.link || !dir.includes("node_modules/")) continue;
    if (pkg.optional && !existsSync(dir)) continue;
    assert(pkg.license, "Missing license identifier for " + dir);
    assert(
      !/GPL/i.test(pkg.license),
      "Review server source distribution for " + dir,
    );
    if (dir.endsWith("/abstract-logging") && pkg.version === "2.0.1") {
      assert(read("licenses/abstract-logging.txt").includes("James Sumners"));
      continue;
    }
    // pg-types and pgpass put their complete MIT text in the README.
    const found = readdirSync(dir, { withFileTypes: true }).some((entry) => {
      if (!entry.isFile()) return false;
      const file = join(dir, entry.name);
      if (/^(licen[cs]e|copying)([.-]|$)/i.test(entry.name))
        return !!read(file);
      return (
        /^readme\.md$/i.test(entry.name) &&
        read(file).includes("Permission is hereby granted")
      );
    });
    assert(found, "Review missing license for " + dir);
  }
}

function checkWeb(app, file) {
  const data = JSON.parse(read(file));
  assert.equal(data.project, license);
  assert.equal(data.notice, read("NOTICE.md"));
  assert.equal(data.thirdParty, read("THIRD_PARTY_NOTICES.md"));
  for (const [name, ids] of Object.entries(data.packages)) {
    assert(ids.length && ids.every((id) => data.texts[id]?.trim()), name);
  }
  const [font, terms] = web[app];
  const packages = Object.keys(data.packages);
  for (const dependency of ["react", font]) {
    const key = packages.find((name) => name.startsWith(dependency + "@"));
    assert(key, app + " missing " + dependency);
    if (dependency === font) {
      assert(
        data.packages[key].some(
          (i) => data.texts[i] === read("licenses/" + terms),
        ),
        key,
      );
    }
  }
  if (app === "participant-portal") {
    assert.equal(data.upstream, read("licenses/Tractus-X-NOTICE.txt"));
    assert.equal(data.edc, read("licenses/EDC-NOTICE.txt"));
    assert.equal(data.catena, read("licenses/Catena-X-NOTICE.txt"));
    assert.equal(data.apache, read("licenses/Apache-2.0.txt"));
    assert.equal(data.attribution, read("licenses/CC-BY-4.0.txt"));
    assert.equal(data.w3c, read("licenses/W3C-2023.txt"));
  }
}

// Inspect the filesystem without starting the image or its entrypoint.
function checkImage(name, ref) {
  const docker = (...args) =>
    execFileSync("docker", args, { encoding: "utf8" }).trim();
  const temp = mkdtempSync(join(tmpdir(), "tx-bootstrap-notices-"));
  let id;
  try {
    id = docker("create", ref);
    const copy = (path) => docker("cp", id + ":" + path, temp);
    copy("/usr/share/doc/tx-bootstrap/.");
    for (const path of [
      "LICENSE",
      "NOTICE.md",
      "THIRD_PARTY_NOTICES.md",
      "licenses",
    ]) {
      execFileSync("diff", ["-r", path, join(temp, path)], {
        stdio: "inherit",
      });
    }
    if (name.startsWith("edc-")) {
      copy("/app/NOTICE.md");
      copy("/app/LICENSE");
      assert.equal(
        read(join(temp, "NOTICE.md")),
        read("licenses/Tractus-X-NOTICE.txt"),
      );
      assert.equal(
        read(join(temp, "LICENSE")),
        read("licenses/Apache-2.0.txt"),
      );
      copy("/app/DEPENDENCIES");
      copy("/opt/java/openjdk/NOTICE");
      copy("/opt/java/openjdk/legal/java.base/LICENSE");
    } else if (name === "federated-catalog") {
      copy("/usr/local/lib/python3.12/LICENSE.txt");
      copy("/app/.venv/lib/python3.12/site-packages/frozendict/__init__.py");
    } else if (name !== "participant-init") {
      copy("/usr/local/LICENSE");
    }
    const app =
      name === "participant-portal-backend" ? "participant-portal" : name;
    if (Object.hasOwn(web, app)) {
      copy("/app/apps/" + app + "/dist/licenses.json");
      checkWeb(app, join(temp, "licenses.json"));
    }
  } finally {
    rmSync(temp, { recursive: true, force: true });
    if (id) docker("rm", "-v", id);
  }
}

function checkSource() {
  assert(
    license.includes("MIT License") &&
      license.includes("Deutsches Forschungszentrum"),
  );
  for (const chart of ["operator", "participant"]) {
    assert.equal(read("deploy/helm/" + chart + "/LICENSE"), license);
  }
  const notices = read("THIRD_PARTY_NOTICES.md");
  for (const [file, text] of [
    ["GPL-2.0", "Version 2, June 1991"],
    ["GPL-3.0", "Version 3, 29 June 2007"],
    ["LGPL-2.0", "Version 2, June 1991"],
    ["LGPL-2.1", "Version 2.1, February 1999"],
    ["LGPL-3.0", "Version 3, 29 June 2007"],
    ["GCC-exception-3.1", "GCC RUNTIME LIBRARY EXCEPTION"],
    ["Classpath-exception-2.0", "independent modules"],
  ]) {
    const path = "licenses/" + file + ".txt";
    assert(notices.includes(path) && read(path).includes(text), path);
  }
  for (const [, path] of notices.matchAll(/\]\((licenses\/[^)]+)\)/g)) {
    if (!path.endsWith("/")) assert(read(path).length > 0, path);
  }
  const api = JSON.parse(
    read(
      "apps/participant-portal/server/src/openapi/participant-api.openapi.json",
    ),
  );
  assert(api.info.description.includes("DFKI adapted the Tractus-X EDC"));
  assert(api.info.license.url.endsWith("/LICENSE-2.0.txt"));
}

const [, , mode, name, ref] = process.argv;
switch (mode) {
  case "source":
    checkSource();
    break;
  case "server":
    checkServerPackages();
    break;
  case "web":
    for (const app of Object.keys(web))
      checkWeb(app, "apps/" + app + "/dist/licenses.json");
    break;
  case "compose":
    assert.equal(
      JSON.parse(read(0))["x-tx-bootstrap-license"]?.trim(),
      license,
    );
    break;
  case "image":
    assert(name && ref, "Expected image name and reference");
    checkImage(name, ref);
    break;
  default:
    throw new Error("Specify source, server, web, compose or image");
}
console.log("License check passed for " + (name || mode));
