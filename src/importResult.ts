// ChatGPT's rendered text can contain Markdown line breaks and HTML indentation.
// Leave valid JSON alone, and never decode HTML inside a quoted value.
export function parseResult(input: string) {
  const text = input.trim().replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '')
  try {
    return JSON.parse(text)
  } catch {
    const cleaned = text.replace(
      /"(?:\\[\s\S]|[^"\\])*"|\\?(?:&#(?:x0*20|32|x0*a0|160);|&nbsp;)|\\+(?=[ \t]*\r?$)|[\u00a0\u200b\ufeff]/gim,
      token => token.startsWith('"')
        ? token.replace(/\\(\\|[.:~])|\r\n?|\n/g, (raw, escaped) =>
            escaped === undefined ? '\\n' : escaped === '\\' ? raw : escaped)
        : ' '
    ).trim()
    if (!cleaned.startsWith('{') || !cleaned.endsWith('}')) {
      throw Error('결과가 일부만 복사됐거나 설명이 섞여 있어요. 연구 ID(run)가 포함된 첫 {부터 마지막 }까지 복사해 주세요.')
    }
    try {
      return JSON.parse(cleaned)
    } catch (error) {
      const line = (error as Error).message.match(/line (\d+)/)?.[1]
      throw Error((line ? 'JSON ' + line + '번째 줄 근처' : 'JSON') + '의 따옴표, 쉼표, 괄호를 확인해 주세요.')
    }
  }
}
