<script setup lang="ts">
import { Image as TiptapImage } from '@tiptap/extension-image'
import StarterKit from '@tiptap/starter-kit'
import { Editor, EditorContent, useEditor } from '@tiptap/vue-3'
import { ElMessage } from 'element-plus'
import { onBeforeUnmount, ref } from 'vue'

import { uploadImage, uploadUrl } from '@/api/tickets'

const props = defineProps<{
  projectId: string
  modelValue: string
  disabled?: boolean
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

function insertUpload(editor: Editor, uploadId: string) {
  editor
    .chain()
    .focus()
    .insertContent({
      type: 'image',
      attrs: { src: uploadUrl(uploadId), 'data-upload-id': uploadId, alt: '复现截图' },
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

const editor = useEditor({
  content: props.modelValue || '',
  editable: !props.disabled,
  extensions: [StarterKit, UploadableImage],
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

defineExpose({
  setContent(html: string) {
    editor.value?.commands.setContent(html || '')
  },
})

onBeforeUnmount(() => editor.value?.destroy())
</script>

<template>
  <div class="steps-editor" :class="{ disabled: props.disabled }">
    <div class="toolbar" v-if="!props.disabled">
      <el-button-group size="small">
        <el-button
          @click="editor?.chain().focus().toggleBold().run()"
          :type="editor?.isActive('bold') ? 'primary' : ''"
          >B</el-button
        >
        <el-button
          @click="editor?.chain().focus().toggleItalic().run()"
          :type="editor?.isActive('italic') ? 'primary' : ''"
          ><i>I</i></el-button
        >
        <el-button
          @click="editor?.chain().focus().toggleBulletList().run()"
          :type="editor?.isActive('bulletList') ? 'primary' : ''"
          >• 列表</el-button
        >
        <el-button
          @click="editor?.chain().focus().toggleOrderedList().run()"
          :type="editor?.isActive('orderedList') ? 'primary' : ''"
          >1. 列表</el-button
        >
        <el-button
          @click="editor?.chain().focus().toggleCodeBlock().run()"
          :type="editor?.isActive('codeBlock') ? 'primary' : ''"
          >代码</el-button
        >
        <el-button @click="pickFiles" :loading="uploading > 0">插图（可粘贴截图）</el-button>
      </el-button-group>
      <input
        ref="fileInput"
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        multiple
        hidden
        @change="onPickChange"
      />
    </div>
    <editor-content :editor="editor" class="content" />
  </div>
</template>

<style scoped>
.steps-editor {
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  overflow: hidden;
}
.steps-editor.disabled {
  background: #f5f7fa;
}
.toolbar {
  padding: 6px 8px;
  border-bottom: 1px solid #ebeef5;
  background: #fafafa;
}
.content :deep(.tiptap) {
  min-height: 140px;
  padding: 10px 12px;
  outline: none;
  font-size: 14px;
}
.content :deep(.tiptap p) {
  margin: 4px 0;
}
.content :deep(.tiptap img) {
  max-width: 100%;
  border-radius: 4px;
  margin: 6px 0;
}
.content :deep(.tiptap pre) {
  background: #f4f4f5;
  padding: 8px;
  border-radius: 4px;
}
</style>
