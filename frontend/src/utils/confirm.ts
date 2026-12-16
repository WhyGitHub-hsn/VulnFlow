/**
 * 确认框封装：用户点「取消」/ 关闭时返回 false，而不是让 Promise reject
 * 产生未处理的 rejection 噪音。
 */
import { ElMessageBox } from 'element-plus'
import type { ElMessageBoxOptions } from 'element-plus'

export async function confirmAction(
  message: string,
  title: string,
  options: ElMessageBoxOptions = {},
): Promise<boolean> {
  try {
    await ElMessageBox.confirm(message, title, { type: 'warning', ...options })
    return true
  } catch {
    return false
  }
}

/** prompt 变体：取消时返回 null。 */
export async function promptAction(
  message: string,
  title: string,
  options: ElMessageBoxOptions = {},
): Promise<string | null> {
  try {
    const { value } = await ElMessageBox.prompt(message, title, { type: 'warning', ...options })
    return (value as string) ?? null
  } catch {
    return null
  }
}
