import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { realpath } from "node:fs/promises";
import { isAbsolute, relative, resolve, sep } from "node:path";

const REPOSITORY_TOOLS = new Set(["read", "grep", "find", "ls"]);

function isWithin(root: string, candidate: string): boolean {
  const pathFromRoot = relative(root, candidate);
  return (
    pathFromRoot === "" ||
    (!pathFromRoot.startsWith(`..${sep}`) &&
      pathFromRoot !== ".." &&
      !isAbsolute(pathFromRoot))
  );
}

export async function assertRepositoryPath(
  repositoryRoot: string,
  requestedPath: string,
): Promise<void> {
  const root = await realpath(repositoryRoot);
  const normalized = requestedPath.replace(/^@/, "") || ".";
  const lexicalPath = resolve(root, normalized);

  if (!isWithin(root, lexicalPath)) {
    throw new Error(`path is outside the repository: ${requestedPath}`);
  }

  try {
    const canonicalPath = await realpath(lexicalPath);
    if (!isWithin(root, canonicalPath)) {
      throw new Error(`path is outside the repository: ${requestedPath}`);
    }
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
  }
}

export function assertRepositoryPattern(pattern: string): void {
  const segments = pattern.split(/[\\/]+/);
  if (isAbsolute(pattern) || segments.includes("..")) {
    throw new Error(`search pattern is outside the repository: ${pattern}`);
  }
}

export async function assertRepositoryToolInput(
  repositoryRoot: string,
  toolName: string,
  input: { path?: unknown; pattern?: unknown; glob?: unknown },
): Promise<void> {
  const requestedPath =
    typeof input.path === "string" && input.path ? input.path : ".";
  await assertRepositoryPath(repositoryRoot, requestedPath);

  if (toolName === "find" && typeof input.pattern === "string") {
    assertRepositoryPattern(input.pattern);
  }
  if (toolName === "grep" && typeof input.glob === "string") {
    assertRepositoryPattern(input.glob.replace(/^!/, ""));
  }
}

export default function researchRepositoryGuard(pi: ExtensionAPI): void {
  pi.on("tool_call", async (event, ctx) => {
    if (!REPOSITORY_TOOLS.has(event.toolName)) return undefined;

    try {
      await assertRepositoryToolInput(
        ctx.cwd,
        event.toolName,
        event.input as { path?: unknown; pattern?: unknown; glob?: unknown },
      );
      return undefined;
    } catch (error) {
      return {
        block: true,
        terminate: true,
        reason:
          error instanceof Error ? error.message : "path is outside the repository",
      };
    }
  });
}
