<script lang="ts">
import { type S } from '../api'
export type Request =
  | { type: 'invoice'; invoice: S['CandidateInvoice']; multiple: boolean }
  | { type: 'classify'; doc: S['DocumentSummary'] }
  | { type: 'file' | 'retry'; file: S['FileInfo'] }
  | { type: 'remove'; line: S['DraftLine'] }
  | { type: 'resolve'; issue: S['IssueOut']; label: string }
  | { type: 'complete' | 'reopen' }
</script>
<script setup lang="ts">
import { computed, ref } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, ApiError, message } from '../api'
import { docNames, obs } from '../fields'
import Modal from '../shared/Modal.vue'
const props = defineProps<{ draft: S['DraftOut']; action: Request }>()
const emit = defineEmits<{ close: []; saved: []; reload: [] }>()
const action = props.action
const title = {
  invoice: action.type === 'invoice' && action.invoice.selected ? 'Làm mới từ hóa đơn' : 'Chọn hóa đơn',
  classify: 'Phân loại chứng từ',
  file: action.type === 'file' && action.file.ignored ? 'Dùng lại tệp' : 'Tạm loại tệp',
  retry: 'Đọc lại tệp',
  remove: 'Loại dòng hàng',
  resolve: 'Giải trình đối soát',
  complete: 'Hoàn tất bản nháp',
  reopen: 'Mở lại bản nháp',
}[action.type]
const reason = ref(''),
  error = ref(''),
  busy = ref(false),
  stale = ref(false)
const kind = ref(action.type === 'classify' ? action.doc.kind : '')
const ignored = ref(action.type === 'classify' && action.doc.ignored)
const replace = ref(false),
  others = ref('review')
const replaceRequired = action.type === 'invoice' && !action.invoice.selected && !!props.draft.lines.length
const ready = computed(() => {
  if (stale.value || busy.value) return false
  if (action.type === 'complete') return true
  if (reason.value.trim().length < 3) return false
  if (action.type === 'classify')
    return kind.value !== action.doc.kind || ignored.value !== action.doc.ignored
  return !replaceRequired || replace.value
})
async function send() {
  if (!ready.value) return
  const base = '/drafts/' + props.draft.id
  let url = '',
    method = 'POST'
  const body: Record<string, unknown> = { expected_revision: props.draft.revision }
  if (action.type !== 'complete') body.reason = reason.value.trim()
  switch (action.type) {
    case 'invoice':
      url = base + '/invoice'
      Object.assign(body, {
        document_id: action.invoice.document_id,
        other_invoices: others.value,
        replace_lines: replace.value,
      })
      break
    case 'classify':
      url = '/documents/' + action.doc.id
      method = 'PATCH'
      if (kind.value !== action.doc.kind) body.kind = kind.value
      if (ignored.value !== action.doc.ignored) body.ignored = ignored.value
      break
    case 'file':
      url = '/files/' + action.file.id
      method = 'PATCH'
      body.ignored = !action.file.ignored
      break
    case 'retry':
      url = '/tasks/' + action.file.id + '/retry'
      break
    case 'remove':
      url = base + '/lines/' + action.line.id + '/remove'
      break
    case 'resolve':
      url = base + '/issues/responses'
      body.fingerprint = action.issue.fingerprint
      break
    case 'complete':
    case 'reopen':
      url = base + '/' + action.type
      break
  }
  busy.value = true
  error.value = ''
  try {
    await api(url, { method, body })
    emit('saved')
  } catch (e) {
    error.value = message(e)
    stale.value = e instanceof ApiError && e.status === 409
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <Modal :title="title" @close="emit('close')" :busy="busy">
    <form class="stack" @submit.prevent="send">
      <template v-if="action.type === 'invoice'">
        <div class="subbox">
          <b
            >{{ obs(action.invoice.fields.invoice_number) }} · {{ obs(action.invoice.fields.total_amount) }}
            {{ obs(action.invoice.fields.currency) }}</b
          >
          <p>{{ action.invoice.locator }} · {{ action.invoice.line_count }} dòng hàng</p>
        </div>
        <p class="hint">
          Thông tin chung sẽ được cập nhật từ các chứng từ đang dùng. Giá trị đã sửa tay được giữ lại.
        </p>
        <label v-if="action.multiple"
          >Các hóa đơn khác<select v-model="others">
            <option value="review">Giữ để xem xét</option>
            <option value="set_aside">Tạm loại các hóa đơn khác</option>
          </select></label
        >
        <label class="check" v-if="draft.lines.length"
          ><input type="checkbox" v-model="replace" />Thay toàn bộ {{ draft.lines.length }} dòng đang có. Cần
          xác nhận lại mã HS của các dòng mới.</label
        >
        <label v-else-if="action.invoice.selected && action.invoice.line_count > 0" class="check">
          <input type="checkbox" v-model="replace" />
          Nhập lại {{ action.invoice.line_count }} dòng từ hóa đơn. Các dòng mới cần được xác nhận mã HS.
        </label>
        <p v-if="replaceRequired" class="warning">Bạn cần xác nhận thay dòng trước khi đổi hóa đơn.</p>
      </template>
      <template v-else-if="action.type === 'classify'">
        <p>{{ action.doc.locator }}</p>
        <label
          >Loại chứng từ<select v-model="kind">
            <option v-for="(name, key) in docNames" :key="key" :value="key">{{ name }}</option>
          </select></label
        >
        <label class="check"
          ><input type="checkbox" v-model="ignored" />Tạm loại chứng từ này khỏi bản nháp</label
        >
      </template>
      <p v-else-if="action.type === 'file' || action.type === 'retry'">
        {{ action.file.filename }} · Tệp gốc vẫn được giữ trong hồ sơ.
      </p>
      <p v-else-if="action.type === 'remove'">
        Loại dòng {{ action.line.position }} · {{ action.line.description || action.line.item_number }} khỏi
        bản nháp này.
      </p>
      <p v-else-if="action.type === 'resolve'">{{ action.label }} · {{ action.issue.message }}</p>
      <p v-else-if="action.type === 'complete'">
        Đánh dấu bản nháp đã hoàn tất để lưu nội bộ. Thao tác này không gửi tờ khai tới cơ quan hải quan.
      </p>
      <p v-else>Cho phép sửa lại tờ khai. Cần hoàn tất lại sau khi chỉnh sửa.</p>
      <label v-if="action.type !== 'complete'"
        >Lý do xác nhận<textarea
          v-model="reason"
          required
          minlength="3"
          maxlength="650"
          rows="3"
          placeholder="Ghi rõ căn cứ của bạn"
          :disabled="busy"
        />
      </label>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <div class="actions">
        <button type="button" class="secondary" :disabled="busy" @click="emit('close')">Hủy</button>
        <button v-if="stale" type="button" class="primary" @click="emit('reload')">Tải lại hồ sơ</button>
        <button v-else class="primary" type="submit" :disabled="!ready">
          <LoaderCircle class="spin" v-if="busy" :size="16" />Xác nhận
        </button>
      </div>
    </form>
  </Modal>
</template>
