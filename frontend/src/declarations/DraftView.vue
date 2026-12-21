<script setup lang="ts">
import { computed, ref, nextTick, onMounted } from 'vue'
import {
  CheckCircle2,
  Plus,
  Pencil,
  MessagesSquare,
  History,
  Trash2,
  FileSearch,
  LoaderCircle,
} from '@lucide/vue'
import { api, message, type S } from '../api'
import { isRecord, groups, labels, required, value, shortDate, lineFields } from '../fields'
import type { Request } from './RevisionDialog.vue'
import Modal from '../shared/Modal.vue'
const props = defineProps<{
  draft: S['DraftOut']
  job: S['JobInfo']
  rules: S['ProfilesOut']
  editable: boolean
  focusLine: string
}>()
const emit = defineEmits<{
  invoice: []
  header: []
  line: [row?: S['DraftLine']]
  action: [request: Request]
  inspect: [id: string]
  direct: [line: S['DraftLine']]
  ask: [line: S['DraftLine']]
}>()
const needed = computed(() => required(props.rules, props.job, props.draft.header))
const pageSize = 25,
  shown = ref(pageSize)
const items = ref<HTMLElement>()
onMounted(async () => {
  if (!props.focusLine) return
  const index = props.draft.lines.findIndex((row) => row.id === props.focusLine)
  if (index < 0) return
  shown.value = Math.max(pageSize, index + 1)
  await nextTick()
  document.getElementById('item-' + props.focusLine)?.scrollIntoView({ block: 'center' })
})
const selected = ref<S['DraftLine']>(),
  error = ref(''),
  busy = ref(false),
  decisions = ref<S['DecisionOut'][]>([])
function documentId(data: unknown) {
  return isRecord(data) && typeof data.document_id === 'string' ? data.document_id : ''
}
function confirmed(line: S['DraftLine']) {
  return isRecord(line.provenance.hs_code) && !!line.provenance.hs_code.decision_id
}
async function history(row: S['DraftLine']) {
  selected.value = row
  busy.value = true
  error.value = ''
  decisions.value = []
  try {
    const result = await api<S['DecisionOut'][]>(
      '/drafts/' + props.draft.id + '/lines/' + row.id + '/hs-decisions',
    )
    if (selected.value?.id === row.id) decisions.value = result
  } catch (e) {
    if (selected.value?.id === row.id) error.value = message(e)
  } finally {
    if (selected.value?.id === row.id) busy.value = false
  }
}
</script>
<template>
  <div v-if="!draft.invoice_id" class="warning">
    Chưa chọn hóa đơn cho bản nháp. <button class="quiet" @click="emit('invoice')">Xem chứng từ</button>
  </div>
  <section class="surface panel">
    <div class="section-title">
      <h2>Thông tin chung</h2>
      <div class="row-actions">
        <button v-if="draft.lines.length" class="quiet" @click="items?.scrollIntoView({ block: 'start' })">
          Đến dòng hàng và mã HS
        </button>
        <button v-if="editable" class="secondary" @click="emit('header')">
          <Pencil :size="15" />Sửa thông tin
        </button>
      </div>
    </div>
    <div class="group" v-for="[title, keys] in groups" :key="title">
      <h3>{{ title }}</h3>
      <dl class="data-grid">
        <template v-for="key in keys" :key="key">
          <div v-if="draft.header[key] != null || needed.has(key)">
            <dt>
              {{ labels[key] }}
              <button
                v-if="documentId(draft.provenance[key])"
                class="source"
                :aria-label="'Nguồn ' + labels[key]"
                title="Xem nguồn"
                @click="emit('inspect', documentId(draft.provenance[key]))"
              >
                <FileSearch :size="14" />
              </button>
            </dt>
            <dd :class="{ 'warn-text': draft.header[key] == null }">
              {{ draft.header[key] == null ? 'Còn thiếu' : value(draft.header[key], key) }}
            </dd>
          </div>
        </template>
      </dl>
    </div>
  </section>
  <section class="surface panel" ref="items">
    <div class="section-title">
      <h2>
        Dòng hàng <small>{{ draft.lines.length }}</small>
      </h2>
      <button v-if="editable" class="secondary" @click="emit('line')"><Plus :size="16" />Thêm dòng</button>
    </div>
    <p v-if="!draft.lines.length" class="muted">Chưa có dòng hàng. Chọn hóa đơn hoặc thêm dòng thủ công.</p>
    <article
      v-for="row in draft.lines.slice(0, shown)"
      :key="row.id"
      :id="'item-' + row.id"
      class="line-card"
    >
      <div class="section-title">
        <h3>Dòng {{ row.position }} · {{ row.item_number || 'Chưa có mã hàng' }}</h3>
        <div class="row-actions" v-if="editable">
          <button class="quiet" @click="emit('line', row)"><Pencil :size="14" />Sửa dòng</button>
          <button
            class="icon"
            title="Loại dòng"
            :aria-label="'Loại dòng ' + row.position"
            @click="emit('action', { type: 'remove', line: row })"
          >
            <Trash2 :size="15" />
          </button>
        </div>
      </div>
      <p>{{ row.description || 'Còn thiếu mô tả' }}</p>
      <dl class="data-grid">
        <template v-for="key in lineFields" :key="key">
          <div
            v-if="
              !['description', 'item_number'].includes(key) &&
              (row[key] != null || rules.required_item.includes(key))
            "
          >
            <dt>
              {{ labels[key] }}
              <button
                v-if="documentId(row.provenance[key])"
                class="source"
                :aria-label="'Nguồn dòng ' + row.position + ' ' + labels[key]"
                title="Xem nguồn"
                @click="emit('inspect', documentId(row.provenance[key]))"
              >
                <FileSearch :size="14" />
              </button>
            </dt>
            <dd :class="{ 'warn-text': row[key] == null }">
              {{ row[key] == null ? 'Còn thiếu' : value(row[key], key) }}
            </dd>
          </div>
        </template>
      </dl>
      <div class="line-hs">
        <div>
          <b>HS · {{ row.hs_code || 'Chưa có mã' }}</b>
          <span v-if="confirmed(row)" class="pill READY"><CheckCircle2 :size="13" />Đã xác nhận</span>
          <span v-else-if="row.hs_code" class="pill REVIEW">Chờ xác nhận</span>
        </div>
        <div class="row-actions">
          <button
            class="icon"
            :aria-label="'Lịch sử HS dòng ' + row.position"
            title="Lịch sử mã HS"
            @click="history(row)"
          >
            <History :size="17" />
          </button>
          <template v-if="editable">
            <button class="secondary" @click="emit('direct', row)">
              {{ row.hs_code ? 'Xác nhận mã HS' : 'Nhập mã HS' }}
            </button>
            <button class="primary" @click="emit('ask', row)">
              <MessagesSquare :size="16" />Hỏi HS Code
            </button>
          </template>
        </div>
      </div>
    </article>
    <button v-if="shown < draft.lines.length" class="secondary" @click="shown += pageSize">
      Xem thêm dòng ({{ shown }} / {{ draft.lines.length }})
    </button>
  </section>
  <Modal v-if="selected" :title="'Lịch sử HS · Dòng ' + selected.position" @close="selected = undefined">
    <p class="loading" v-if="busy"><LoaderCircle :size="16" class="spin" />Đang tải…</p>
    <p class="error" v-else-if="error">{{ error }}</p>
    <p class="muted" v-else-if="!decisions.length">Chưa có quyết định áp mã cho dòng này.</p>
    <div v-else class="stack">
      <div v-for="item in decisions" :key="item.id" class="subbox">
        <b>{{ item.code }} · {{ shortDate(item.created_at) }}</b>
        <p>{{ item.reason }}</p>
        <small>{{ item.message_id ? 'Từ hội thoại' : 'Nhập trực tiếp' }}</small>
      </div>
    </div>
  </Modal>
</template>
