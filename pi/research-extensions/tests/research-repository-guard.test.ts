import assert from "node:assert/strict";
import { mkdir, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, test } from "node:test";
import { mkdtemp } from "node:fs/promises";

import {
  assertRepositoryPath,
  assertRepositoryPattern,
  assertRepositoryToolInput,
} from "../research-repository-guard.ts";

describe("research repository guard", () => {
  test("allows paths inside the repository", async () => {
    const root = await mkdtemp(join(tmpdir(), "psc-research-root-"));
    await mkdir(join(root, "src"));
    await writeFile(join(root, "src", "app.ts"), "export {};");

    await assert.doesNotReject(assertRepositoryPath(root, "src/app.ts"));
    await assert.doesNotReject(assertRepositoryPath(root, "."));
  });

  test("blocks relative and absolute paths outside the repository", async () => {
    const root = await mkdtemp(join(tmpdir(), "psc-research-root-"));

    await assert.rejects(assertRepositoryPath(root, "../secret"), /outside/);
    await assert.rejects(assertRepositoryPath(root, "/etc/passwd"), /outside/);
  });

  test("blocks traversal and absolute search patterns", async () => {
    const root = await mkdtemp(join(tmpdir(), "psc-research-root-"));

    assert.throws(() => assertRepositoryPattern("../outside/**"), /outside/);
    assert.throws(() => assertRepositoryPattern("/tmp/**"), /outside/);
    assert.doesNotThrow(() => assertRepositoryPattern("src/**/*.ts"));
    assert.doesNotThrow(() => assertRepositoryPattern("*.ts"));
    await assert.rejects(
      assertRepositoryToolInput(root, "find", {
        path: ".",
        pattern: "../outside/**",
      }),
      /outside/,
    );
  });

  test("blocks symlinks that escape the repository", async () => {
    const root = await mkdtemp(join(tmpdir(), "psc-research-root-"));
    const outside = await mkdtemp(join(tmpdir(), "psc-research-outside-"));
    await writeFile(join(outside, "secret.txt"), "secret");
    await symlink(outside, join(root, "linked"));

    await assert.rejects(
      assertRepositoryPath(root, "linked/secret.txt"),
      /outside/,
    );
  });
});
