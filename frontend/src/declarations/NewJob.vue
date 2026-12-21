<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from 'vue'
import {
  ArrowDownToLine,
  ArrowUpFromLine,
  ArrowRight,
  LoaderCircle,
  FileSpreadsheet,
  Info,
} from '@lucide/vue'
import { api, type S, requestKey, upload, receipt, uploadError, ApiError } from '../api'
import FilesInput from './FilesInput.vue'
const emit = defineEmits<{ open: [id: string, note: string]; change: [] }>()
const props = defineProps<{ canEdit: boolean; stats?: S['Dashboard'] }>()
const direction = ref<'IMPORT' | 'EXPORT'>('IMPORT')
const prefix = () => (direction.value === 'IMPORT' ? 'NK' : 'XK')
const gen = () =>
  prefix() +
  '-' +
  new Date().toISOString().slice(2, 10).replaceAll('-', '') +
  '-' +
  requestKey().slice(0, 5).toUpperCase()
const code = ref(gen()),
  business = ref(''),
  procedure = ref('')
const files = ref<File[]>([])
const error = ref(''),
  busy = ref(false)
let lastBody = '',
  key = requestKey(),
  uploadKey = requestKey()
const created = ref<S['JobInfo']>()
let active = true
onBeforeUnmount(() => {
  active = false
})
watch(
  files,
  () => {
    uploadKey = requestKey()
  },
  { flush: 'sync' },
)
watch(direction, () => {
  if (/^(NK|XK)-\d{6}-[0-9A-F]{5}$/.test(code.value)) code.value = prefix() + code.value.slice(2)
})
async function sample() {
  error.value = ''
  busy.value = true
  try {
    const response = await fetch('/zeikan-sample.xlsx')
    if (!response.ok) throw Error()
    files.value = [
      new File([await response.blob()], 'zeikan-sample.xlsx', {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
    ]
    if (!business.value) business.value = 'Công ty Minh Họa'
    if (!procedure.value) procedure.value = 'Kinh doanh'
  } catch {
    error.value = 'Không mở được tệp mẫu. Vui lòng thử lại.'
  } finally {
    busy.value = false
  }
}
async function submit() {
  if (busy.value || !props.canEdit) return
  const body = {
    direction: direction.value,
    business: business.value.trim(),
    code: code.value.trim(),
    procedure: procedure.value.trim(),
  }
  if (!body.business || !body.code || !body.procedure) {
    error.value = 'Vui lòng nhập đủ thông tin hồ sơ.'
    return
  }
  if (JSON.stringify(body) !== lastBody) {
    key = requestKey()
    lastBody = JSON.stringify(body)
  }
  error.value = ''
  busy.value = true
  try {
    if (!created.value) {
      created.value = await api<S['JobInfo']>('/jobs', { body, key })
    }
    if (!active) return
    let note = ''
    if (files.value.length) note = receipt(await upload(created.value.id, files.value, uploadKey))
    emit('open', created.value.id, note)
  } catch (e) {
    if (created.value) emit('change')
    if (e instanceof ApiError && e.status === 409 && !created.value) key = requestKey()
    error.value = (created.value ? 'Hồ sơ đã tạo. ' : '') + uploadError(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="page new-page">
    <div class="page-head">
      <div>
        <h1>{{ canEdit ? 'Tạo tờ khai hải quan' : 'Danh sách chứng từ' }}</h1>
        <p class="muted">
          {{
            canEdit
              ? 'Tạo tờ khai bằng AI đang được nâng cấp. Vui lòng chỉ thử với chứng từ mẫu.'
              : 'Chọn hồ sơ ở thanh bên để xem chứng từ và bản nháp.'
          }}
        </p>
      </div>
    </div>
    <form v-if="canEdit" class="surface new-form" @submit.prevent="submit">
      <fieldset :disabled="busy || !!created">
        <legend>Chiều khai báo</legend>
        <div class="direction">
          <button
            v-for="dir in ['IMPORT', 'EXPORT'] as const"
            type="button"
            :key="dir"
            :aria-pressed="direction === dir"
            @click="direction = dir"
          >
            <component :is="dir === 'IMPORT' ? ArrowDownToLine : ArrowUpFromLine" :size="19" />{{
              dir === 'IMPORT' ? 'Nhập khẩu' : 'Xuất khẩu'
            }}
          </button>
        </div>
        <div class="two-col">
          <label
            >Doanh nghiệp<input
              v-model="business"
              maxlength="180"
              required
              placeholder="Nhập tên doanh nghiệp"
          /></label>
          <label
            >Loại hình<input
              v-model="procedure"
              list="procedures"
              required
              maxlength="180"
              placeholder="Chọn hoặc nhập loại hình"
          /></label>
          <datalist id="procedures">
            <option>Kinh doanh</option>
            <option>Sản xuất xuất khẩu</option>
            <option>Gia công</option>
            <option>Phi mậu dịch</option>
          </datalist>
        </div>
        <label
          >Mã hồ sơ<input
            v-model="code"
            required
            maxlength="80"
            pattern="[A-Za-z0-9_.\-][A-Za-z0-9_. \/\-]*"
            title="Dùng chữ không dấu, số, khoảng trắng hoặc dấu . / _ -"
        /></label>
      </fieldset>
      <div class="upload-head">
        <strong>Chứng từ</strong
        ><button
          type="button"
          class="quiet"
          v-if="!files.length && !created"
          :disabled="busy"
          @click="sample"
        >
          <FileSpreadsheet :size="16" />Dùng tệp mẫu
        </button>
      </div>
      <FilesInput v-model="files" :disabled="busy" />
      <p class="hint">
        <Info :size="15" />Bản thử lưu dữ liệu trích xuất. Chỉ dùng tệp mẫu, không tải chứng từ khách hàng.
      </p>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <div class="actions">
        <button
          v-if="created"
          type="button"
          class="secondary"
          :disabled="busy"
          @click="emit('open', created.id, '')"
        >
          Mở hồ sơ
        </button>
        <button class="primary" :disabled="busy" type="submit">
          <LoaderCircle v-if="busy" :size="18" class="spin" />{{
            busy
              ? 'Đang gửi…'
              : created
                ? 'Tiếp tục'
                : files.length
                  ? 'Tạo hồ sơ và gửi ' + files.length + ' tệp'
                  : 'Tạo hồ sơ'
          }}<ArrowRight v-if="!busy" :size="17" />
        </button>
      </div>
    </form>
    <section v-if="stats" class="stats" aria-label="Tổng quan hồ sơ">
      <span
        ><b>{{ stats.total }}</b> hồ sơ</span
      >
      <span
        ><b>{{ stats.by_status.PROCESSING }}</b> đang xử lý</span
      >
      <span
        ><b>{{ stats.review_jobs }}</b> cần kiểm tra</span
      >
      <span
        ><b>{{ stats.by_status.COMPLETED }}</b> hoàn tất</span
      >
    </section>
  </div>
</template>
