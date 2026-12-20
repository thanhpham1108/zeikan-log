<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { LoaderCircle } from '@lucide/vue'
import { api, message, type S } from '../api'
import { eventNames, shortDate, labels, isRecord, value } from '../fields'
const props = defineProps<{ id: string }>()
const events = ref<S['HistoryEntry'][]>([]),
  more = ref(true),
  loading = ref(false),
  error = ref('')
async function load() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  const before = events.value.at(-1)?.revision
  try {
    const result = await api<S['HistoryEntry'][]>(
      '/drafts/' + props.id + '/history?limit=50' + (before ? '&before=' + before : ''),
    )
    events.value.push(...result)
    more.value = result.length === 50
  } catch (e) {
    error.value = message(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>
<template>
  <section class="surface panel">
    <h2>Lịch sử hồ sơ</h2>
    <p v-if="!loading && !error && !events.length" class="muted">Hồ sơ chưa có thay đổi.</p>
    <article class="history-row" v-for="event in events" :key="event.revision">
      <span class="pill">#{{ event.revision }}</span>
      <div>
        <b>{{ eventNames[event.action] || event.action }}</b><span v-if="event.detail.code">
          · {{ event.detail.code }}</span
        >
        <p v-if="event.detail.reason">{{ event.detail.reason }}</p>
        <div v-if="isRecord(event.detail.fields)" class="hint">
          <span v-for="(v, k) in event.detail.fields" :key="k">{{ labels[k] || k }} · {{ value(v, k) }}</span>
        </div>
      </div>
      <small>{{ shortDate(event.created_at) }}</small>
    </article>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <button v-if="more" class="secondary" :disabled="loading" @click="load">
      <LoaderCircle class="spin" v-if="loading" :size="16" />{{
        error ? 'Thử lại' : loading ? 'Đang tải…' : 'Xem thêm'
      }}
    </button>
  </section>
</template>
