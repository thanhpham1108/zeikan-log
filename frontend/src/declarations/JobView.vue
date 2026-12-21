<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { LoaderCircle, Check, RefreshCw, X, Plus, ArrowRight } from '@lucide/vue'
import { api, message, type S, type HSTarget } from '../api'
import { statusNames } from '../fields'
import JobFiles from './JobFiles.vue'
import RevisionDialog, { type Request } from './RevisionDialog.vue'
import Evidence from './Evidence.vue'
import ConfirmHS from '../hs/ConfirmHS.vue'
import FieldEditor from './FieldEditor.vue'
import DraftView from './DraftView.vue'
import IssuesView from './IssuesView.vue'
import HistoryList from './HistoryList.vue'

const props = defineProps<{ id: string; tab: string; note: string; canEdit: boolean; focusLine: string }>()
const emit = defineEmits<{
  tab: [tab: string]
  changed: []
  ask: [target: HSTarget]
  dismiss: []
  newJob: []
}>()
const job = ref<S['JobDetail']>(),
  draft = ref<S['DraftOut']>(),
  mapping = ref<S['MappingOut']>(),
  rules = ref<S['ProfilesOut']>()
const loading = ref(false),
  error = ref(''),
  saved = ref('')
const document = ref(''),
  action = ref<Request>(),
  edit = ref<{ type: 'header' | 'line'; line?: S['DraftLine']; focus?: string }>()
const hs = ref<S['DraftLine']>()
const blocking = computed(() => draft.value?.issues.filter((i) => i.blocking).length ?? 0)
const processing = computed(
  () =>
    job.value?.status === 'PROCESSING' ||
    !!job.value?.files.some((f) => !f.ignored && ['PROCESSING', 'QUEUED'].includes(f.state)),
)
const completed = computed(() => job.value?.status === 'COMPLETED')
const editable = computed(
  () =>
    !!draft.value && props.canEdit && !completed.value && !processing.value && !loading.value && !error.value,
)
const parts = [
  ['files', 'Chứng từ'],
  ['draft', 'Bản nháp'],
  ['issues', 'Đối soát'],
  ['history', 'Lịch sử'],
]
const controller = new AbortController()
let timer: number | undefined
async function load() {
  if (loading.value || controller.signal.aborted) return
  clearTimeout(timer)
  loading.value = true
  error.value = ''
  const previous = job.value?.revision
  const options = { signal: controller.signal }
  try {
    for (let i = 0; i < 3; i++) {
      const current = await api<S['JobDetail']>('/jobs/' + props.id, options)
      if (controller.signal.aborted) return
      job.value = current
      if (processing.value) {
        draft.value = undefined
        mapping.value = undefined
        timer = window.setTimeout(load, 2200)
        break
      }
      const base = '/drafts/' + current.draft_id
      const [d, m, r] = await Promise.all([
        api<S['DraftOut']>(base, options),
        api<S['MappingOut']>(base + '/mapping', options),
        rules.value ?? api<S['ProfilesOut']>('/rules', options),
      ])
      if (controller.signal.aborted) return
      if (current.revision === d.revision && d.revision === m.revision) {
        draft.value = d
        mapping.value = m
        rules.value = r
        break
      }
      if (i === 2) throw Error('Hồ sơ vừa thay đổi. Hãy tải lại để xem phiên bản đồng nhất.')
    }
    if (previous !== job.value?.revision && (previous !== undefined || props.tab === 'files')) emit('changed')
  } catch (e) {
    if (!controller.signal.aborted) error.value = message(e)
  } finally {
    loading.value = false
  }
}
function target(row: S['DraftLine']): HSTarget {
  return {
    jobId: props.id,
    draftId: draft.value!.id,
    lineId: row.id,
    revision: draft.value!.revision,
    label: job.value!.code + ' · Dòng ' + row.position,
    description: [row.description || row.item_number, row.attributes].filter(Boolean).join(', '),
  }
}
function dismiss() {
  saved.value = ''
  emit('dismiss')
}
function close() {
  action.value = undefined
  edit.value = undefined
  hs.value = undefined
}
function reload() {
  close()
  dismiss()
  void load()
}
function updated(note: string, next?: string) {
  close()
  dismiss()
  saved.value = note
  if (next) emit('tab', next)
  void load()
}
function done() {
  const kind = action.value?.type
  updated(
    kind === 'complete' ? 'Đã hoàn tất bản nháp nội bộ. Chưa gửi tờ khai tới hải quan.' : 'Đã lưu thay đổi.',
    kind === 'invoice' || kind === 'complete' ? 'draft' : undefined,
  )
}
function startLine(line?: S['DraftLine'], focus?: string) {
  edit.value = { type: 'line', line, focus }
}
onMounted(load)
onBeforeUnmount(() => {
  clearTimeout(timer)
  controller.abort()
})
</script>
<template>
  <div class="page job-page stack">
    <p v-if="error" role="alert" class="error">
      {{ error }} <button class="quiet" @click="reload">Tải lại hồ sơ</button>
    </p>
    <p class="loading" v-else-if="!job"><LoaderCircle class="spin" :size="18" />Đang mở hồ sơ…</p>
    <template v-if="job">
      <header class="page-head">
        <div>
          <div class="row-actions">
            <h1>{{ job.code }}</h1>
            <span :class="['pill', job.status]">{{ statusNames[job.status] }}</span>
          </div>
          <p class="muted">
            {{ job.direction === 'IMPORT' ? 'Nhập khẩu' : 'Xuất khẩu' }} · {{ job.procedure }} ·
            {{ job.business }}
          </p>
        </div>
        <div class="row-actions">
          <button
            class="icon"
            title="Cập nhật"
            aria-label="Tải lại hồ sơ"
            :disabled="loading"
            @click="reload"
          >
            <RefreshCw :class="{ spin: loading }" :size="17" />
          </button>
          <button class="secondary" v-if="canEdit" @click="emit('newJob')">
            <Plus :size="16" />Hồ sơ mới
          </button>
          <button
            class="secondary"
            v-if="completed && canEdit && draft"
            :disabled="loading || !!error"
            @click="action = { type: 'reopen' }"
          >
            Mở lại
          </button>
          <button
            v-if="editable && draft?.can_complete"
            class="primary"
            @click="action = { type: 'complete' }"
          >
            <Check :size="16" />Hoàn tất bản nháp
          </button>
        </div>
      </header>
      <div class="notice" role="status" v-if="note || saved">
        <span>{{ note || saved }}</span><button class="icon" aria-label="Đóng thông báo" @click="dismiss">
          <X :size="16" />
        </button>
      </div>
      <nav class="tabbar" aria-label="Nội dung hồ sơ">
        <button
          v-for="[part, label] in parts"
          :key="part"
          :aria-pressed="tab === part"
          @click="emit('tab', part)"
        >
          {{ label }}<span v-if="part === 'issues' && blocking" class="count">{{ blocking }}</span>
        </button>
        <small>Phiên bản {{ job.revision }}</small>
      </nav>
      <p v-if="processing" role="status" class="loading">
        <LoaderCircle class="spin" :size="18" />Đang đọc chứng từ. Hồ sơ sẽ tự cập nhật.
      </p>
      <template v-if="!error">
        <JobFiles
          v-if="tab === 'files'"
          :job="job"
          :mapping="mapping"
          :editable="editable"
          @action="action = $event"
          @inspect="document = $event"
          @draft="emit('tab', 'draft')"
          @updated="updated"
        />
        <HistoryList v-else-if="tab === 'history'" :key="job.revision" :id="job.draft_id" />
        <template v-else-if="draft && rules && !processing">
          <DraftView
            v-if="tab === 'draft'"
            :focus-line="focusLine"
            :draft="draft"
            :job="job"
            :rules="rules"
            :editable="editable"
            @invoice="emit('tab', 'files')"
            @header="edit = { type: 'header' }"
            @line="startLine"
            @action="action = $event"
            @inspect="document = $event"
            @ask="emit('ask', target($event))"
            @direct="hs = $event"
          />
          <IssuesView
            v-else
            :draft="draft"
            :job="job"
            :editable="editable"
            @files="emit('tab', 'files')"
            @header="edit = { type: 'header', focus: $event }"
            @line="startLine"
            @direct="hs = $event"
            @action="action = $event"
            @inspect="document = $event"
          />
          <div class="actions" v-if="blocking && tab === 'draft'">
            <button class="secondary" @click="emit('tab', 'issues')">
              Xem {{ blocking }} mục cần xử lý<ArrowRight :size="16" />
            </button>
          </div>
        </template>
        <p class="loading" v-else-if="loading && !processing">
          <LoaderCircle class="spin" :size="16" />Đang đọc bản nháp…
        </p>
      </template>
      <Evidence v-if="document" :id="document" @close="document = ''" />
      <RevisionDialog
        v-if="draft && action"
        :draft="draft"
        :action="action"
        @close="close"
        @saved="done"
        @reload="reload"
      />
      <ConfirmHS
        v-if="draft && hs"
        :target="target(hs)"
        :initial-code="hs.hs_code ?? ''"
        @close="close"
        @saved="updated('Đã xác nhận mã HS cho dòng hàng.')"
      />
      <FieldEditor
        v-if="draft && rules && edit"
        :job="job"
        :draft="draft"
        :rules="rules"
        :edit="edit"
        @close="close"
        @saved="done"
        @reload="reload"
      />
    </template>
  </div>
</template>
