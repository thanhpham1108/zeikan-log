<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, message, type S } from '../api'
import { docNames, labels } from '../fields'
import Modal from '../shared/Modal.vue'
const props = defineProps<{ id: string }>()
defineEmits<{ close: [] }>()
const data = ref<S['DocumentOut']>(),
  error = ref(''),
  count = ref(20)
const ev = computed(() => data.value?.evidence)
const rows = computed(() => {
  if (!ev.value) return []
  const head = { section: 'Thông tin chung', entries: ev.value.fields }
  return [
    head,
    ...ev.value.lines.slice(0, count.value).map((entries, i) => ({ section: 'Dòng ' + (i + 1), entries })),
  ]
})
async function load() {
  error.value = ''
  try {
    data.value = await api<S['DocumentOut']>('/documents/' + props.id + '/observations')
  } catch (e) {
    error.value = message(e)
  }
}
onMounted(load)
</script>
<template>
  <Modal wide title="Dữ liệu trích xuất" @close="$emit('close')">
    <div v-if="ev && data" class="stack">
      <div>
        <h3>{{ docNames[data.kind] }} · {{ data.locator }}</h3>
        <p class="muted">{{ data.method }} · {{ ev.classification.reason }}</p>
      </div>
      <div class="scroll-table" v-if="ev.lines.length || Object.keys(ev.fields).length">
        <table>
          <thead>
            <tr>
              <th>Trường</th>
              <th>Giá trị gốc</th>
              <th>Chuẩn hóa</th>
              <th>Vị trí</th>
              <th>Độ tin cậy</th>
            </tr>
          </thead>
          <tbody v-for="row in rows" :key="row.section">
            <tr v-if="Object.keys(row.entries).length">
              <th colspan="5">{{ row.section }}</th>
            </tr>
            <tr v-for="(item, key) in row.entries" :key="key">
              <td>{{ labels[key] || key }}</td>
              <td>{{ item.raw }}</td>
              <td>{{ item.value }}</td>
              <td>{{ item.locator }}</td>
              <td>{{ item.confidence != null ? Math.round(item.confidence * 100) + '%' : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="muted">Chưa tách được trường dữ liệu.</p>
      <button v-if="ev.lines.length > count" class="secondary" @click="count += 20">
        Xem thêm dòng ({{ count }} / {{ ev.lines.length }})
      </button>
      <details v-if="ev.text">
        <summary>Nội dung văn bản</summary>
        <pre>{{ ev.text }}</pre>
      </details>
    </div>
    <p class="error" v-else-if="error" role="alert">
      {{ error }} <button class="quiet" @click="load">Thử lại</button>
    </p>
    <p class="loading" v-else><LoaderCircle class="spin" :size="18" />Đang mở dữ liệu…</p>
  </Modal>
</template>
