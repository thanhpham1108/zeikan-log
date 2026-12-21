<script setup lang="ts">
import { ref, watch } from 'vue'
import { Check, Download, FileText, LoaderCircle, Plus, RefreshCw, ArrowRight } from '@lucide/vue'
import { type S, download, message, receipt, requestKey, upload, uploadError } from '../api'
import { docNames, taskNames, obs } from '../fields'
import type { Request } from './RevisionDialog.vue'
import Modal from '../shared/Modal.vue'
import FilesInput from './FilesInput.vue'
const props = defineProps<{ job: S['JobDetail']; mapping?: S['MappingOut']; editable: boolean }>()
const emit = defineEmits<{
  action: [request: Request]
  inspect: [id: string]
  updated: [note: string]
  draft: []
}>()
const loading = ref(''),
  error = ref(''),
  adding = ref(false),
  files = ref<File[]>([]),
  busy = ref(false),
  problem = ref('')
let key = requestKey()
watch(
  files,
  () => {
    key = requestKey()
  },
  { flush: 'sync' },
)
async function saveFile(file: S['FileInfo']) {
  if (loading.value) return
  loading.value = file.id
  error.value = ''
  try {
    await download(file.id, file.filename)
  } catch (e) {
    error.value = message(e)
  } finally {
    loading.value = ''
  }
}
function showUpload() {
  problem.value = ''
  adding.value = true
}
async function add() {
  if (!files.value.length || busy.value) return
  busy.value = true
  problem.value = ''
  try {
    const result = await upload(props.job.id, files.value, key)
    files.value = []
    adding.value = false
    emit('updated', receipt(result) || 'Đã nhận tệp bổ sung.')
  } catch (e) {
    problem.value = uploadError(e)
  } finally {
    busy.value = false
  }
}
function name(id: string) {
  return props.job.files.find((f) => f.id === id)?.filename
}
</script>
<template>
  <section class="surface panel" v-if="mapping && job.files.length">
    <div class="section-title">
      <h2>Hóa đơn cho bản nháp</h2>
      <button class="quiet" @click="emit('draft')">Xem bản nháp<ArrowRight :size="15" /></button>
    </div>
    <p v-if="!mapping.invoices.length" class="hint">
      Chưa có hóa đơn đang dùng. Hãy bổ sung tệp hoặc phân loại lại chứng từ bên dưới.
    </p>
    <p v-else class="hint">
      Chọn một hóa đơn để lấy thông tin chung và các dòng hàng. Bạn có thể xem dữ liệu gốc trước khi chọn.
    </p>
    <article v-for="invoice in mapping.invoices" :key="invoice.document_id" class="invoice-row">
      <div>
        <b
          >{{ obs(invoice.fields.invoice_number) }} · {{ obs(invoice.fields.total_amount) }}
          {{ obs(invoice.fields.currency) }}</b
        >
        <span v-if="invoice.selected" class="pill READY"><Check :size="13" />Đang dùng</span>
        <p class="muted">
          {{ name(invoice.file_id) }} · {{ invoice.locator }} · {{ invoice.line_count }} dòng
        </p>
        <p class="warn-text" v-if="invoice.similar_to.length">
          Có {{ invoice.similar_to.length }} hóa đơn trùng số. Kiểm tra phiên bản trước khi chọn.
        </p>
      </div>
      <div class="row-actions">
        <button class="quiet" @click="emit('inspect', invoice.document_id)">Xem nguồn</button>
        <button
          v-if="editable"
          :class="invoice.selected ? 'secondary' : 'primary'"
          @click="emit('action', { type: 'invoice', invoice, multiple: mapping.invoices.length > 1 })"
        >
          {{ invoice.selected ? 'Làm mới từ hóa đơn' : 'Chọn hóa đơn' }}
        </button>
      </div>
    </article>
  </section>
  <section class="surface panel">
    <div class="section-title">
      <h2>
        Tệp trong hồ sơ <small>{{ job.files.length }}</small>
      </h2>
      <button v-if="editable" class="secondary" @click="showUpload"><Plus :size="16" />Thêm tệp</button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="!job.files.length" class="muted">
      Hồ sơ chưa có tệp. Bạn có thể tải hóa đơn, phiếu đóng gói và các chứng từ liên quan.
    </p>
    <article v-for="file in job.files" :key="file.id" class="file-card">
      <div class="file-heading">
        <span class="item-symbol"><FileText :size="18" /></span>
        <div class="file-info">
          <b>{{ file.filename }}</b>
          <div class="row-actions">
            <span :class="['pill', file.ignored ? '' : file.state]">{{
              file.ignored ? 'Tạm loại' : taskNames[file.state]
            }}</span>
            <small v-if="file.occurrences.length > 1"
              >Trùng nội dung · {{ file.occurrences.length }} lần nhận</small
            >
          </div>
        </div>
        <div class="row-actions">
          <button
            v-if="editable && file.state === 'FAILED' && !file.ignored"
            class="quiet"
            @click="emit('action', { type: 'retry', file })"
          >
            <RefreshCw :size="14" />Đọc lại
          </button>
          <button v-if="editable" class="quiet" @click="emit('action', { type: 'file', file })">
            {{ file.ignored ? 'Dùng lại' : 'Tạm loại' }}
          </button>
          <button
            class="icon"
            :disabled="!!loading"
            :aria-label="'Tải về ' + file.filename"
            title="Tải về tệp gốc"
            @click="saveFile(file)"
          >
            <LoaderCircle v-if="loading === file.id" class="spin" :size="17" /><Download v-else :size="17" />
          </button>
        </div>
      </div>
      <p class="error" v-if="file.error">{{ file.error }}</p>
      <p class="warning" v-for="warning in file.warnings" :key="warning">{{ warning }}</p>
      <div class="doc-row" v-for="doc in file.documents" :key="doc.id">
        <button class="quiet" @click="emit('inspect', doc.id)">
          {{ docNames[doc.kind] || doc.kind }} · {{ doc.locator }}
        </button>
        <span v-if="doc.ignored" class="pill">Tạm loại</span>
        <small>{{ doc.method }}</small>
        <button
          class="quiet"
          v-if="editable && !file.ignored"
          @click="emit('action', { type: 'classify', doc })"
        >
          Phân loại
        </button>
      </div>
      <details v-if="file.occurrences.length > 1 || file.occurrences.some((o) => o.parent_file_id)">
        <summary>Nguồn tệp</summary>
        <p v-for="o in file.occurrences" :key="o.id">
          {{ o.filename }}{{ o.parent_file_id ? ' · Đính kèm trong ' + name(o.parent_file_id) : '' }}
        </p>
      </details>
    </article>
  </section>
  <Modal v-if="adding" :busy="busy" title="Bổ sung chứng từ" @close="adding = false">
    <div class="stack">
      <FilesInput v-model="files" :disabled="busy" />
      <p v-if="problem" class="error" role="alert">{{ problem }}</p>
      <div class="actions">
        <button class="secondary" :disabled="busy" @click="adding = false">Hủy</button
        ><button class="primary" :disabled="busy || !files.length" @click="add">
          <LoaderCircle v-if="busy" class="spin" :size="16" />Gửi tệp
        </button>
      </div>
    </div>
  </Modal>
</template>
