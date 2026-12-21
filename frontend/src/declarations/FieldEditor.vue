<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, ApiError, message, type S } from '../api'
import { groups, lineFields, labels, numeric, dates, required, formValue } from '../fields'
import Modal from '../shared/Modal.vue'

const props = defineProps<{
  job: S['JobInfo']
  draft: S['DraftOut']
  rules: S['ProfilesOut']
  edit: { type: 'header' | 'line'; line?: S['DraftLine']; focus?: string }
}>()
const emit = defineEmits<{ close: []; saved: []; reload: [] }>()
const header = props.edit.type === 'header'
const line = props.edit.line
const title = header ? 'Sửa thông tin chung' : line ? 'Sửa dòng ' + line.position : 'Thêm dòng hàng'
const sections: [string, string[]][] = header ? groups : [['Thông tin hàng hóa', lineFields]]
const source: Record<string, unknown> = header ? props.draft.header : (line ?? {})
const fields = sections.flatMap(([, keys]) => keys)
const original = Object.fromEntries(fields.map((k) => [k, formValue(k, source[k])]))
const form = ref<Record<string, string>>({ ...original })
const reason = ref(''),
  busy = ref(false),
  error = ref(''),
  stale = ref(false)
const needed = computed(() => {
  if (header) return required(props.rules, props.job, form.value)
  const keys = new Set(props.rules.required_item)
  if (form.value.quantity2 || form.value.unit2) {
    keys.add('quantity2')
    keys.add('unit2')
  }
  if (form.value.net_weight || form.value.gross_weight) keys.add('weight_unit')
  return keys
})
const changes = computed(() => {
  const updated: Record<string, string | boolean | null> = {}
  for (const k of fields) {
    let s = form.value[k].trim()
    if (k === 'currency') s = s.toUpperCase()
    if (s !== original[k]) updated[k] = s === '' ? null : k.endsWith('_required') ? s === 'true' : s
  }
  return updated
})
const changed = computed(() => Object.keys(changes.value))
const impactsHS = computed(
  () =>
    changed.value.some((k) => ['description', 'as_of', 'item_number', 'attributes'].includes(k)) &&
    !!(header ? props.draft.lines.some((l) => l.hs_code) : line?.hs_code),
)
function maxLength(key: string) {
  if (key === 'currency') return 3
  if (key === 'description') return 3000
  if (
    [
      'invoice_number',
      'country_of_origin',
      'bl_number',
      'vessel',
      'voyage',
      'port_of_loading',
      'port_of_discharge',
      'item_number',
      'unit',
    ].includes(key)
  )
    return 180
  return 512
}
async function save() {
  if (!changed.value.length || reason.value.trim().length < 3 || busy.value || stale.value) return
  busy.value = true
  error.value = ''
  try {
    let url = '/drafts/' + props.draft.id
    if (!header) url += '/lines' + (line ? '/' + line.id : '')
    await api(url, {
      method: header || line ? 'PATCH' : 'POST',
      body: { expected_revision: props.draft.revision, fields: changes.value, reason: reason.value.trim() },
    })
    emit('saved')
  } catch (e) {
    error.value = message(e)
    stale.value = e instanceof ApiError && e.status === 409
  } finally {
    busy.value = false
  }
}
onMounted(() => {
  if (props.edit.focus) document.getElementById('edit-' + props.edit.focus)?.focus()
})
</script>
<template>
  <Modal :title="title" :busy="busy" wide @close="emit('close')">
    <form class="stack" @submit.prevent="save">
      <p class="hint">
        Dấu * chỉ trường cần có khi hoàn tất. Có thể lưu từng phần. Xóa nội dung để đặt lại giá trị trống.
      </p>
      <fieldset v-for="[name, keys] of sections" :key="name" class="edit-section" :disabled="busy || stale">
        <legend>{{ name }}</legend>
        <div class="two-col">
          <label v-for="key in keys" :key="key" :class="{ missing: needed.has(key) && !form[key] }">
            <span>{{ labels[key] }}<b v-if="needed.has(key)"> *</b></span>
            <select v-if="key.endsWith('_required')" :id="'edit-' + key" v-model="form[key]">
              <option value="">Chưa xác định</option>
              <option value="true">Có</option>
              <option value="false">Không</option>
            </select>
            <textarea
              v-else-if="key === 'description'"
              :id="'edit-' + key"
              v-model="form[key]"
              rows="2"
              maxlength="3000"
            />
            <input
              v-else
              :id="'edit-' + key"
              v-model="form[key]"
              :type="dates.includes(key) ? 'date' : 'text'"
              :inputmode="numeric.includes(key) ? 'decimal' : undefined"
              :maxlength="maxLength(key)"
              :pattern="
                numeric.includes(key)
                  ? '[0-9]+([.][0-9]{1,10})?'
                  : key === 'currency'
                    ? '[A-Za-z]{3}'
                    : undefined
              "
              :title="
                numeric.includes(key)
                  ? 'Dùng dấu chấm cho phần thập phân, không phân tách hàng nghìn.'
                  : undefined
              "
              :placeholder="numeric.includes(key) ? 'VD 12.50' : key === 'currency' ? 'VD USD' : undefined"
            />
          </label>
        </div>
      </fieldset>
      <p v-if="impactsHS" class="warning">
        Thay đổi này sẽ yêu cầu xác nhận lại mã HS của dòng hàng liên quan.
      </p>
      <label
        >Lý do chỉnh sửa<textarea
          v-model="reason"
          required
          minlength="3"
          maxlength="650"
          rows="2"
          :disabled="busy"
          placeholder="Ghi rõ căn cứ bổ sung hoặc chỉnh sửa"
        />
      </label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <div class="actions">
        <button type="button" class="secondary" :disabled="busy" @click="emit('close')">Hủy</button>
        <button v-if="stale" type="button" class="primary" @click="emit('reload')">Bỏ sửa và tải lại</button>
        <button
          v-else
          type="submit"
          class="primary"
          :disabled="busy || !changed.length || reason.trim().length < 3"
        >
          <LoaderCircle v-if="busy" class="spin" :size="16" />Lưu thay đổi{{
            changed.length ? ' (' + changed.length + ')' : ''
          }}
        </button>
      </div>
    </form>
  </Modal>
</template>
