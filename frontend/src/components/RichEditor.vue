<script setup lang="ts">
/**
 * 通用富文本编辑器（Tiptap）——提单页各字段共用，产出语义化 HTML。
 *
 * Word 报告适配契约：输出仅含语义标签（h1-h3/p/ul/ol/li/pre>code/strong/
 * em/u/s/a/blockquote/hr/img），无内联样式；后端消毒白名单与之对应
 * （backend/app/services/sanitize.py），未来 html→docx 转换按标签映射样式。
 */
import { Image as TiptapImage } from '@tiptap/extension-image'
import Link from '@tiptap/extension-link'
import Underline from '@tiptap/extension-underline'
import { Extension } from '@tiptap/core'
import type { EditorState, Transaction } from 'prosemirror-state'
import StarterKit from '@tiptap/starter-kit'
import { Editor, EditorContent, useEditor } from '@tiptap/vue-3'
import { ElMessage } from 'element-plus'
import { onBeforeUnmount, ref } from 'vue'

import { uploadImage, uploadUrl } from '@/api/tickets'

const props = defineProps<{
  projectId: string
  modelValue: string
  disabled?: boolean
  minHeight?: number
}>()
const emit = defineEmits<{ (e: 'update:modelValue', html: string): void }>()

const fileInput = ref<HTMLInputElement | null>(null)
let uploading = 0

// 扩展 Image：支持 data-upload-id 属性（消毒白名单契约，见 contracts/api.md §4）
const UploadableImage = TiptapImage.extend({
  name: 'image',
  addAttributes() {
    return {
      ...this.parent?.(),
      'data-upload-id': { default: null },
    }
  },
})

/** 尾随空段落：内容末尾不是段落时自动补一个，避免"光标困在代码块里" */
const TrailingParagraph = Extension.create({
  name: 'trailingParagraph',
  appendTransaction(transactions: Transaction[], _oldState: EditorState, newState: EditorState) {
    if (!transactions.some((tr: Transaction) => tr.docChanged)) return null
    const last = newState.doc.lastChild
    if (last && last.type.name !== 'paragraph') {
      return newState.tr.insert(
        newState.doc.content.size,
        newState.schema.nodes.paragraph.create(),
      )
    }
    return null
  },
})

function insertUpload(editor: Editor, uploadId: string) {
  editor
    .chain()
    .focus()
    .insertContent({
      type: 'image',
      attrs: { src: uploadUrl(uploadId), 'data-upload-id': uploadId, alt: '截图' },
    })
    .run()
}

async function uploadFiles(files: File[]) {
  const images = files.filter((f) =>
    ['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes(f.type),
  )
  const oversize = files.filter((f) => f.size > 5 * 1024 * 1024)
  if (oversize.length) ElMessage.error('图片不能超过 5MB')
  const rejected = files.length - images.length - oversize.length
  if (rejected > 0) ElMessage.error('仅支持 png/jpg/webp/gif 图片')

  for (const file of images) {
    uploading++
    try {
      const { upload_id } = await uploadImage(props.projectId, file)
      insertUpload(editor.value!, upload_id)
    } catch (e) {
      ElMessage.error((e as Error).message)
    } finally {
      uploading--
    }
  }
}

/** 行内代码（智能）：未选中文字时不落入"输入模式陷阱"，给出提示 */
function toggleInlineCode() {
  const ed = editor.value
  if (!ed) return
  const { empty } = ed.state.selection
  if (empty && !ed.isActive('code')) {
    ElMessage.warning('请先选中文字，再设置行内代码')
    return
  }
  ed.chain().focus().toggleCode().run()
}

/** 插入/编辑链接：仅接受 http(s)，空地址时取消链接 */
function toggleLink() {
  const ed = editor.value
  if (!ed) return
  if (ed.isActive('link')) {
    ed.chain().focus().unsetLink().run()
    return
  }
  const previous = (ed.getAttributes('link').href as string) ?? ''
  // eslint-disable-next-line no-alert
  const url = window.prompt('链接地址（http/https）：', previous)
  if (url === null) return
  const trimmed = url.trim()
  if (!trimmed) {
    ed.chain().focus().unsetLink().run()
    return
  }
  if (!/^https?:\/\//i.test(trimmed)) {
    ElMessage.error('链接仅支持 http/https 地址')
    return
  }
  ed.chain().focus().setLink({ href: trimmed }).run()
}

const editor = useEditor({
  content: props.modelValue || '',
  editable: !props.disabled,
  extensions: [
    StarterKit.configure({ heading: { levels: [1, 2, 3] } }),
    Underline,
    Link.configure({ protocols: ['http', 'https'], autolink: true }),
    UploadableImage,
    TrailingParagraph,
  ],
  onUpdate({ editor }) {
    emit('update:modelValue', editor.isEmpty ? '' : editor.getHTML())
  },
  editorProps: {
    handlePaste: (_view, event) => {
      const files = Array.from(event.clipboardData?.files ?? [])
      if (files.length) {
        event.preventDefault()
        void uploadFiles(files)
        return true
      }
      return false
    },
    handleDrop: (_view, event) => {
      const files = Array.from(event.dataTransfer?.files ?? [])
      if (files.length) {
        event.preventDefault()
        void uploadFiles(files)
        return true
      }
      return false
    },
  },
})

function pickFiles() {
  fileInput.value?.click()
}

function onPickChange(e: Event) {
  const input = e.target as HTMLInputElement
  void uploadFiles(Array.from(input.files ?? []))
  input.value = ''
}

function clearFormatting() {
  editor.value?.chain().focus().clearNodes().unsetAllMarks().run()
}

defineExpose({
  setContent(html: string) {
    editor.value?.commands.setContent(html || '')
  },
})

onBeforeUnmount(() => editor.value?.destroy())
</script>

<template>
  <div class="rich-editor" :class="{ disabled: props.disabled }">
    <div class="toolbar" v-if="!props.disabled">
      <div class="tb-group">
        <button
          type="button" class="tb-btn" title="撤销 (Ctrl+Z)"
          @click="editor?.chain().focus().undo().run()"
        >↶</button>
        <button
          type="button" class="tb-btn" title="重做 (Ctrl+Y)"
          @click="editor?.chain().focus().redo().run()"
        >↷</button>
      </div>
      <div class="tb-sep" />
      <div class="tb-group">
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('heading', { level: 1 }) }"
          title="标题 1" @click="editor?.chain().focus().toggleHeading({ level: 1 }).run()"
        >H1</button>
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('heading', { level: 2 }) }"
          title="标题 2" @click="editor?.chain().focus().toggleHeading({ level: 2 }).run()"
        >H2</button>
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('heading', { level: 3 }) }"
          title="标题 3" @click="editor?.chain().focus().toggleHeading({ level: 3 }).run()"
        >H3</button>
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('paragraph') && !editor?.isActive('heading') }"
          title="正文" @click="editor?.chain().focus().setParagraph().run()"
        >¶</button>
      </div>
      <div class="tb-sep" />
      <div class="tb-group">
        <button
          type="button" class="tb-btn b" :class="{ on: editor?.isActive('bold') }"
          title="加粗 (Ctrl+B)" @click="editor?.chain().focus().toggleBold().run()"
        >B</button>
        <button
          type="button" class="tb-btn i" :class="{ on: editor?.isActive('italic') }"
          title="斜体 (Ctrl+I)" @click="editor?.chain().focus().toggleItalic().run()"
        >I</button>
        <button
          type="button" class="tb-btn u" :class="{ on: editor?.isActive('underline') }"
          title="下划线 (Ctrl+U)" @click="editor?.chain().focus().toggleUnderline().run()"
        >U</button>
        <button
          type="button" class="tb-btn s" :class="{ on: editor?.isActive('strike') }"
          title="删除线" @click="editor?.chain().focus().toggleStrike().run()"
        >S</button>
        <button
          type="button" class="tb-btn mono" :class="{ on: editor?.isActive('code') }"
          title="行内代码（先选中文字）" @click="toggleInlineCode"
        >&lt;/&gt;</button>
      </div>
      <div class="tb-sep" />
      <div class="tb-group">
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('bulletList') }"
          title="无序列表" @click="editor?.chain().focus().toggleBulletList().run()"
        >•≡</button>
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('orderedList') }"
          title="有序列表" @click="editor?.chain().focus().toggleOrderedList().run()"
        >1≡</button>
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('blockquote') }"
          title="引用" @click="editor?.chain().focus().toggleBlockquote().run()"
        >❝</button>
        <button
          type="button" class="tb-btn mono" :class="{ on: editor?.isActive('codeBlock') }"
          title="代码块（Ctrl+Enter 退出）" @click="editor?.chain().focus().toggleCodeBlock().run()"
        >{ }</button>
        <button
          type="button" class="tb-btn" title="分割线"
          @click="editor?.chain().focus().setHorizontalRule().run()"
        >—</button>
        <button
          type="button" class="tb-btn" :class="{ on: editor?.isActive('link') }"
          title="链接（http/https）" @click="toggleLink"
        >🔗</button>
      </div>
      <div class="tb-sep" />
      <div class="tb-group">
        <button
          type="button" class="tb-btn" title="插图 / 粘贴截图（png/jpg/webp/gif ≤5MB）"
          @click="pickFiles"
        >🖼<span v-if="uploading > 0" class="uploading">…</span></button>
        <button
          type="button" class="tb-btn" title="清除格式"
          @click="clearFormatting"
        >⌫</button>
      </div>
      <input
        ref="fileInput"
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        multiple
        hidden
        @change="onPickChange"
      />
    </div>
    <editor-content :editor="editor" class="content" :style="{ minHeight: (minHeight ?? 140) + 'px' }" />
  </div>
</template>

<style scoped>
.rich-editor {
  border: 1px solid var(--vf-line-soft, #e8edf5);
  border-radius: 10px;
  overflow: hidden;
  background: #fff;
  width: 100%;
  transition: border-color 0.15s;
}
.rich-editor:focus-within {
  border-color: var(--el-color-primary-light-5, #a7a3f2);
}
.rich-editor.disabled {
  background: var(--el-fill-color-light, #f6f8fc);
}
.toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  padding: 5px 8px;
  border-bottom: 1px solid var(--vf-line-soft, #e8edf5);
  background: #f8fafc;
}
.tb-group {
  display: flex;
  align-items: center;
  gap: 2px;
}
.tb-sep {
  width: 1px;
  height: 16px;
  background: var(--vf-line, #e2e8f0);
  margin: 0 4px;
}
.tb-btn {
  min-width: 26px;
  height: 26px;
  padding: 0 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--vf-text, #334155);
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background 0.12s, color 0.12s;
}
.tb-btn:hover {
  background: var(--el-fill-color, #f2f5fa);
  color: var(--vf-ink, #0f172a);
}
.tb-btn.on {
  background: var(--el-color-primary-light-9, #ededfc);
  color: var(--el-color-primary, #4f46e5);
  font-weight: 600;
}
.tb-btn.b { font-weight: 700; }
.tb-btn.i { font-style: italic; font-family: Georgia, serif; }
.tb-btn.u { text-decoration: underline; }
.tb-btn.s { text-decoration: line-through; }
.tb-btn.mono { font-family: ui-monospace, Consolas, monospace; }
.uploading {
  color: var(--el-color-warning);
}
.content :deep(.tiptap) {
  padding: 10px 14px;
  outline: none;
  font-size: 14px;
  line-height: 1.75;
  color: var(--vf-text, #334155);
}
.content :deep(.tiptap p) {
  margin: 4px 0;
}
.content :deep(.tiptap h1),
.content :deep(.tiptap h2),
.content :deep(.tiptap h3) {
  margin: 12px 0 6px;
  color: var(--vf-ink, #0f172a);
  font-weight: 600;
}
.content :deep(.tiptap h1) { font-size: 1.35em; }
.content :deep(.tiptap h2) { font-size: 1.2em; }
.content :deep(.tiptap h3) { font-size: 1.08em; }
.content :deep(.tiptap ul),
.content :deep(.tiptap ol) {
  padding-left: 22px;
  margin: 4px 0;
}
.content :deep(.tiptap blockquote) {
  border-left: 3px solid var(--el-color-primary-light-7, #cac8f7);
  background: var(--el-fill-color-light, #f6f8fc);
  margin: 6px 0;
  padding: 6px 12px;
  border-radius: 0 6px 6px 0;
  color: var(--vf-text-2, #64748b);
}
.content :deep(.tiptap pre) {
  background: #0f172a;
  color: #e2e8f0;
  padding: 10px 12px;
  border-radius: 8px;
  font-family: ui-monospace, Consolas, monospace;
  font-size: 12.5px;
  overflow-x: auto;
}
.content :deep(.tiptap code) {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 0.92em;
  background: var(--el-fill-color, #f2f5fa);
  border-radius: 4px;
  padding: 1px 5px;
}
.content :deep(.tiptap pre code) {
  background: transparent;
  padding: 0;
  color: inherit;
}
.content :deep(.tiptap img) {
  max-width: 100%;
  border-radius: 6px;
  margin: 6px 0;
}
.content :deep(.tiptap a) {
  color: var(--el-color-primary, #4f46e5);
}
.content :deep(.tiptap hr) {
  border: none;
  border-top: 1px solid var(--vf-line, #e2e8f0);
  margin: 10px 0;
}
</style>
