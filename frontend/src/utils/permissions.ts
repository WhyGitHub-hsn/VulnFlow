/** 操作授权级别：展示文案与判定。 */

export type OperationLevel = 'edit_delete' | 'edit' | 'view'

export const OP_LEVEL_ZH: Record<OperationLevel, string> = {
  edit_delete: '编辑和删除',
  edit: '仅编辑',
  view: '仅浏览',
}

export const OP_LEVELS: OperationLevel[] = ['edit_delete', 'edit', 'view']

export function normalizeLevel(v: string | undefined | null): OperationLevel {
  return v === 'edit' || v === 'view' ? v : 'edit_delete'
}

export const canEdit = (level: OperationLevel) => level !== 'view'
export const canDelete = (level: OperationLevel) => level === 'edit_delete'
