const ENVIRONMENT_ASSIGNMENT = /^([A-Za-z_][A-Za-z0-9_]*)(=)([^\r\n]*)(\r?)$/gm;
const CREDENTIAL_MARKER = /(?:^|_)(?:TOKEN|KEY|SECRET|PASSWORD)(?:_|$)/i;

export function redactBashText(text: string): string {
  return text.replace(
    ENVIRONMENT_ASSIGNMENT,
    (line, name: string, separator: string, _value: string, carriageReturn: string) =>
      CREDENTIAL_MARKER.test(name)
        ? `${name}${separator}[REDACTED]${carriageReturn}`
        : line,
  );
}

type ContentBlock = { type: string; text?: string };
type RedactedResult<TContent extends ContentBlock, TStructured> = {
  content?: TContent[];
  structuredContent?: TStructured;
};

export function redactBashResult<TContent extends ContentBlock, TStructured>(
  content: TContent[],
  structuredContent: TStructured | undefined,
): RedactedResult<TContent, TStructured> | undefined {
  let contentChanged = false;
  const redactedContent = content.map((block) => {
    if (block.type !== "text" || typeof block.text !== "string") return block;

    const text = redactBashText(block.text);
    if (text === block.text) return block;

    contentChanged = true;
    return { ...block, text };
  });

  const structuredRecord =
    structuredContent !== null &&
    typeof structuredContent === "object" &&
    !Array.isArray(structuredContent)
      ? (structuredContent as Record<string, unknown>)
      : undefined;
  const output = structuredRecord?.output;
  const redactedOutput = typeof output === "string" ? redactBashText(output) : output;
  const structuredContentChanged = redactedOutput !== output;

  if (!contentChanged && !structuredContentChanged) return undefined;

  return {
    ...(contentChanged ? { content: redactedContent } : {}),
    ...(structuredRecord
      ? {
          structuredContent: (structuredContentChanged
            ? { ...structuredRecord, output: redactedOutput }
            : { ...structuredRecord }) as TStructured,
        }
      : {}),
  };
}
