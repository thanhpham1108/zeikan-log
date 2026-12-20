<script setup lang="ts">
import { ref } from 'vue'
import { CloudUpload, FileText, X } from '@lucide/vue'
const files = defineModel<File[]>({ required: true })
const props = defineProps<{ disabled?: boolean }>()
const drag = ref(false),
  error = ref('')
const allowed = '.pdf,.xls,.xlsx,.xlsm,.jpg,.jpeg,.png,.msg'
function add(next: FileList | null) {
  drag.value = false
  if (!next || props.disabled) return
  const warnings: string[] = []
  const updated = files.value.slice()
  for (const file of next) {
    if (
      !allowed.split(',').includes('.' + file.name.toLowerCase().split('.').at(-1)) ||
      file.size === 0 ||
      file.size > 20 * 1024 ** 2
    ) {
      warnings.push(file.name + ' không đúng định dạng, rỗng hoặc quá 20 MB.')
    } else if (
      updated.length >= 30 ||
      updated.reduce((n, f) => n + f.size, 0) + file.size > 64 * 1024 ** 2 - 32768
    ) {
      warnings.push('Cần chia thành nhiều lần tải. Mỗi lần tối đa 30 tệp và 64 MB.')
      break
    } else updated.push(file)
  }
  if (updated.length !== files.value.length) files.value = updated
  error.value = warnings.join(' ')
}
function choose(e: Event) {
  const input = e.target as HTMLInputElement
  add(input.files)
  input.value = ''
}
function size(n: number) {
  return n >= 1024 ** 2 ? (n / 1024 ** 2).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB'
}
</script>
<template>
  <div class="drop-wrap">
    <label
      class="dropzone"
      :class="{ drag, compact: files.length }"
      @dragover.prevent="drag = !disabled"
      @dragleave="drag = false"
      @drop.prevent="add($event.dataTransfer?.files ?? null)"
    >
      <input
        type="file"
        :accept="allowed"
        multiple
        class="sr-only"
        aria-label="Chọn chứng từ"
        :disabled="disabled"
        @change="choose"
      />
      <span class="drop-icon"><CloudUpload :size="26" /></span>
      <span
        ><b>{{ files.length ? 'Thêm tài liệu' : 'Kéo thả chứng từ vào đây' }}</b> hoặc <em>chọn tệp</em></span
      >
      <small v-if="!files.length">PDF, Excel, JPG, PNG, MSG · Tối đa 20 MB mỗi tệp</small>
    </label>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <ul v-if="files.length" class="staged">
      <li v-for="(f, i) in files" :key="i">
        <FileText :size="17" /><span>{{ f.name }}</span
        ><small>{{ size(f.size) }}</small
        ><button
          type="button"
          class="icon"
          :disabled="disabled"
          :aria-label="'Loại ' + f.name"
          @click="files = files.filter((_, index) => i !== index)"
        >
          <X :size="16" />
        </button>
      </li>
    </ul>
  </div>
</template>
