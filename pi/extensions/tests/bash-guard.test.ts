import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { classifyBashCommand } from "../bash-guard/policy.ts";
import { redactBashResult, redactBashText } from "../bash-guard/redaction.ts";

type Action = ReturnType<typeof classifyBashCommand>["action"];

function expectAction(command: string, expected: Action): void {
  assert.equal(classifyBashCommand(command).action, expected, command);
}

describe("credential redaction", () => {
  test("redacts credential assignments anywhere in output", () => {
    assert.equal(
      redactBashText("API_KEY=first\nordinary output\nNPM_TOKEN=middle\nDD_PASSWORD=last"),
      "API_KEY=[REDACTED]\nordinary output\nNPM_TOKEN=[REDACTED]\nDD_PASSWORD=[REDACTED]",
    );
  });

  test("matches credential markers case-insensitively", () => {
    assert.equal(
      redactBashText("api_key=one\nMixed_Secret_Value=two\nUSER_password=three"),
      "api_key=[REDACTED]\nMixed_Secret_Value=[REDACTED]\nUSER_password=[REDACTED]",
    );
  });

  test("redacts empty and multiple credential values", () => {
    assert.equal(
      redactBashText("EMPTY_TOKEN=\nACCESS_KEY=value\nCLIENT_SECRET=another"),
      "EMPTY_TOKEN=[REDACTED]\nACCESS_KEY=[REDACTED]\nCLIENT_SECRET=[REDACTED]",
    );
  });

  test("preserves final newlines and CRLF line endings", () => {
    assert.equal(
      redactBashText("API_KEY=value\n"),
      "API_KEY=[REDACTED]\n",
    );
    assert.equal(
      redactBashText("API_KEY=value\r\nNPM_TOKEN=other\r\n"),
      "API_KEY=[REDACTED]\r\nNPM_TOKEN=[REDACTED]\r\n",
    );
  });

  test("redacts output while preserving a nonzero-command status", () => {
    const result = redactBashResult(
      [{ type: "text", text: "API_KEY=value\n\nCommand exited with code 1" }],
      undefined,
    );

    assert.deepEqual(result, {
      content: [
        { type: "text", text: "API_KEY=[REDACTED]\n\nCommand exited with code 1" },
      ],
    });
  });

  test("leaves ordinary output and non-credential assignments unchanged", () => {
    const text = "ordinary output\nHOME=/tmp/home\nMONKEY=banana\nCOUNT=3\n";

    assert.equal(redactBashText(text), text);
  });

  test("does not redact credential-like prose or non-assignment lines", () => {
    const text = "API_KEY appears here\nprefix API_KEY=value\nAPI-KEY=value\n";

    assert.equal(redactBashText(text), text);
  });

  test("leaves non-text content blocks unchanged", () => {
    const content = [{ type: "image", data: "API_KEY=value" }];

    assert.equal(redactBashResult(content, undefined), undefined);
    assert.deepEqual(content, [{ type: "image", data: "API_KEY=value" }]);
  });

  test("redacts model-facing and structured output without changing metadata", () => {
    const details = {
      truncation: { truncated: true, outputLines: 2 },
      fullOutputPath: "/tmp/dummy-output",
    };
    const usage = { input: 1, output: 2 };
    const event = {
      content: [
        { type: "text", text: "API_KEY=dummy-secret\nCommand exited with code 1" },
      ],
      structuredContent: {
        output: "API_KEY=dummy-secret\n",
        truncated: true,
        full_output_path: "/tmp/dummy-output",
        exit_code: 1,
        wall_time_seconds: 0.1,
      },
      details,
      usage,
      isError: true,
    };

    const patch = redactBashResult(event.content, event.structuredContent);
    const result = { ...event, ...patch };

    assert.deepEqual(result.content, [
      { type: "text", text: "API_KEY=[REDACTED]\nCommand exited with code 1" },
    ]);
    assert.deepEqual(result.structuredContent, {
      output: "API_KEY=[REDACTED]\n",
      truncated: true,
      full_output_path: "/tmp/dummy-output",
      exit_code: 1,
      wall_time_seconds: 0.1,
    });
    assert.equal(result.details, details);
    assert.equal(result.usage, usage);
    assert.equal(result.isError, true);
    assert.equal(JSON.stringify(result).includes("dummy-secret"), false);
  });

  test("returns no patch when model-facing and structured output are unchanged", () => {
    assert.equal(
      redactBashResult(
        [{ type: "text", text: "HOME=/tmp/home" }],
        { output: "HOME=/tmp/home", exit_code: 0, truncated: false },
      ),
      undefined,
    );
  });
});

describe("simple shell syntax", () => {
  test("allows metacharacters that are inert inside arguments", () => {
    expectAction('rg "foo|bar" .', "allow");
    expectAction('python -c "print(1); print(2)"', "allow");
    expectAction('grep "a>b" file', "allow");
    expectAction("printf '%s|%s' a b", "allow");
    expectAction("echo \\|", "allow");
    expectAction("echo '$(date)'", "allow");
  });

  test("blocks composition, redirection, and command substitution", () => {
    for (const command of [
      "echo foo; echo bar",
      "echo foo && echo bar",
      "echo foo | cat",
      "echo foo > output",
      "cat < input",
      'echo "$(date)"',
      "echo `date`",
      "echo foo\necho bar",
      "echo \0",
    ]) {
      expectAction(command, "block");
    }
  });

  test("blocks empty input", () => {
    expectAction("", "block");
    expectAction("   ", "block");
  });
});

describe("hard blocks", () => {
  test("covers each prohibited operation family", () => {
    for (const command of [
      "sudo true",
      "/usr/bin/doas true",
      "su root",
      "shutdown now",
      "reboot",
      "mount /dev/x /mnt",
      "umount /mnt",
      "mkfs.ext4 /dev/x",
      "fdisk /dev/x",
      "parted /dev/x",
      "wipefs /dev/x",
      "cryptsetup erase volume",
      "MIX_ENV=prod mix ecto.drop",
      "MIX_ENV=production mix ecto.reset",
      "env MIX_ENV=prod mix ecto.rollback",
      "docker run --privileged image",
      "docker run -v /:/host image",
      "docker run --mount type=bind,source=/,dst=/host image",
      "docker run --mount type=bind,src=/,dst=/host image",
    ]) {
      expectAction(command, "block");
    }
  });

  test("does not mistake a subdirectory mount for host root", () => {
    expectAction("docker run -v /tmp:/tmp image", "allow");
    expectAction("docker run --mount type=bind,src=/tmp,dst=/tmp image", "allow");
  });
});

describe("approval gates", () => {
  test("covers each high-impact operation family", () => {
    for (const command of [
      "rm -rf tmp",
      "rm -fr tmp",
      "rm --recursive tmp",
      "git push origin main",
      "git reset --hard HEAD",
      "git clean -fd",
      "git branch -D old",
      "git branch --delete --force old",
      "terraform apply",
      "terraform destroy",
      "terraform import x y",
      "terraform force-unlock lock",
      "terraform state mv x y",
      "terraform state rm x",
      "terraform state push state.tfstate",
      "kubectl delete pod app",
      "helm upgrade app chart",
      "gh pr merge 123",
      "jira issue transition ABC-123 Done",
      "mix ecto.drop",
      "npm publish",
      "mix hex.publish",
      "docker system prune",
      "pkill server",
    ]) {
      expectAction(command, "confirm");
    }
  });
});

describe("invocation normalization", () => {
  test("recognizes paths, wrappers, assignments, and global options", () => {
    for (const command of [
      "/usr/bin/git push",
      "env git push",
      "command /usr/bin/git -C repo push",
      "CI=1 git push",
      "terraform -chdir=infra destroy",
      "kubectl --context prod delete pod app",
      "docker --context prod system prune",
      "npm --workspace package publish",
      "gh --repo org/repo pr merge 1",
    ]) {
      expectAction(command, "confirm");
    }
  });

  test("honors environment removal", () => {
    expectAction("MIX_ENV=prod env -u MIX_ENV mix ecto.drop", "confirm");
  });
});
