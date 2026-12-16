/**
 * 富文本字段判定与渲染辅助。
 *
 * 契约：新工单的 description/location/payload 为 Tiptap 语义化 HTML
 * （后端已消毒）；历史工单为纯文本——按特征区分渲染路径。
 */
const HTML_TAG_RE =
  /<\/?(p|div|ul|ol|li|h[1-6]|pre|blockquote|img|strong|em|u|s|del|br|hr|a|code|span|mark)\b/i

export function looksLikeHtml(value: string | null | undefined): boolean {
  return !!value && HTML_TAG_RE.test(value)
}
