<script setup lang="ts">
import { ref, computed } from 'vue'
import { issueNames, labels, value, docNames } from '../fields'
import type { S } from '../api'
import type { Request } from './RevisionDialog.vue'
const props = defineProps<{ draft: S['DraftOut']; job: S['JobDetail']; editable: boolean }>()
const emit = defineEmits<{
  files: []
  header: [key: string]
  line: [row?: S['DraftLine'], focus?: string]
  direct: [line: S['DraftLine']]
  inspect: [id: string]
  action: [request: Request]
}>()
const all = ref(false),
  limit = ref(50)
const blocking = computed(() => props.draft.issues.filter((i) => i.blocking))
const items = computed(() => (all.value || !blocking.value.length ? props.draft.issues : blocking.value))
const lines = computed(() => new Map(props.draft.lines.map((r) => [r.id, r])))
function label(field: string) {
  const [kind, id = '', key = ''] = field.split('/')
  if (kind === 'header') return labels[id] || id
  if (kind === 'lines' && id)
    return 'Dòng ' + (lines.value.get(id)?.position ?? '') + ' · ' + (labels[key] || key)
  if (kind === 'files') return props.job.files.find((f) => f.id === id)?.filename ?? 'Tệp'
  if (kind === 'documents') {
    const doc = props.job.files.flatMap((f) => f.documents).find((d) => d.id === id)
    return doc ? (docNames[doc.kind] || doc.kind) + ' · ' + doc.locator : 'Chứng từ'
  }
  return labels[kind] ?? field
}
function resolve(field: string) {
  const [kind, id = '', key = ''] = field.split('/')
  if (kind === 'header') return emit('header', id)
  if (kind === 'lines') {
    const row = lines.value.get(id)
    if (key === 'hs_code' && row) emit('direct', row)
    else emit('line', row, key)
  } else emit('files')
}
</script>
<template>
  <section class="surface panel">
    <div class="section-title">
      <h2>{{ blocking.length ? 'Cần xử lý ' + blocking.length + ' mục' : 'Đã xử lý các mục bắt buộc' }}</h2>
      <label v-if="blocking.length && draft.issues.length > blocking.length" class="check"
        ><input v-model="all" type="checkbox" />Hiện cả mục đã xử lý và khớp</label
      >
    </div>
    <article v-for="item in items.slice(0, limit)" :key="item.fingerprint" class="issue-row">
      <div class="issue-text">
        <div>
          <span :class="['pill', item.resolution ? 'READY' : item.status]">{{
            item.resolution ? 'Đã giải trình' : issueNames[item.status]
          }}</span
          ><b>{{ label(item.field) }}</b>
        </div>
        <p>{{ item.message }}</p>
        <p class="muted" v-if="item.resolution">{{ item.resolution }}</p>
        <div v-if="item.sources.length" class="row-actions">
          <template v-for="(source, n) in item.sources" :key="n"
            ><button
              class="quiet"
              v-if="typeof source.document_id === 'string'"
              @click="emit('inspect', source.document_id)"
            >
              {{ source.locator || 'Xem nguồn' }}{{ source.value != null ? ' · ' + value(source.value) : '' }}
            </button></template
          >
        </div>
      </div>
      <div class="row-actions" v-if="editable && item.blocking">
        <button
          v-if="item.resolvable"
          class="quiet"
          @click="emit('action', { type: 'resolve', issue: item, label: label(item.field) })"
        >
          Giải trình
        </button>
        <button class="secondary" @click="resolve(item.field)">
          {{
            item.field.startsWith('header/') || item.field.startsWith('lines') ? 'Bổ sung' : 'Xem chứng từ'
          }}
        </button>
      </div>
    </article>
    <button v-if="limit < items.length" class="secondary" @click="limit += 50">
      Xem thêm ({{ limit }} / {{ items.length }})
    </button>
  </section>
</template>
