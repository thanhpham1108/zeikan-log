<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { LoaderCircle, ArrowUpRight } from '@lucide/vue'
import { api, message, type HSPick, type HSTarget, type S } from '../api'
import Modal from '../shared/Modal.vue'
const props = defineProps<{ target: HSTarget | null; pick?: HSPick; initialCode?: string }>()
const emit = defineEmits<{ saved: [jobId: string, lineId: string]; close: [] }>()
const query = ref(''),
  list = ref<S['JobInfo'][]>([]),
  draft = ref<S['DraftOut']>()
const jobId = ref(''),
  lineId = ref(''),
  busy = ref(false),
  error = ref(''),
  reason = ref('')
const code = ref(props.pick?.entry.code || props.initialCode || '')
const candidate = ref(props.pick?.entry)
const choice = computed<HSTarget | undefined>(() => {
  if (props.target) return props.target
  const line = draft.value?.lines.find((l) => l.id === lineId.value)
  if (!draft.value || !line || draft.value.job_id !== jobId.value) return
  return {
    jobId: jobId.value,
    draftId: draft.value.id,
    lineId: line.id,
    revision: draft.value.revision,
    label: 'Dòng ' + line.position,
    description: line.description || '',
  }
})
watch(code, () => {
  if (candidate.value?.code !== code.value) candidate.value = undefined
  error.value = ''
})
async function jobs() {
  if (props.target || busy.value) return
  error.value = ''
  busy.value = true
  try {
    const res = await api<S['JobPage']>('/jobs?size=100&q=' + encodeURIComponent(query.value.trim()))
    list.value = res.items.filter((j) => j.status !== 'COMPLETED' && j.status !== 'PROCESSING')
    draft.value = undefined
    jobId.value = ''
    lineId.value = ''
  } catch (e) {
    error.value = message(e)
  } finally {
    busy.value = false
  }
}
async function loadJob() {
  const job = list.value.find((j) => j.id === jobId.value)
  lineId.value = ''
  draft.value = undefined
  error.value = ''
  if (!job) return
  busy.value = true
  try {
    draft.value = await api<S['DraftOut']>('/drafts/' + job.draft_id)
  } catch (e) {
    error.value = message(e)
  } finally {
    busy.value = false
  }
}
async function check() {
  if (!/^\d{8}$/.test(code.value)) {
    error.value = 'Nhập đủ 8 chữ số của mã HS.'
    return
  }
  busy.value = true
  error.value = ''
  try {
    candidate.value = await api<S['Entry']>('/hs/codes/' + code.value)
  } catch (e) {
    error.value = message(e)
  } finally {
    busy.value = false
  }
}
async function submit() {
  const dest = choice.value
  if (
    !dest ||
    busy.value ||
    reason.value.trim().length < 3 ||
    !candidate.value ||
    candidate.value.code !== code.value
  )
    return
  busy.value = true
  error.value = ''
  try {
    await api('/drafts/' + dest.draftId + '/lines/' + dest.lineId + '/hs-decisions', {
      body: {
        code: code.value,
        reason: reason.value.trim(),
        expected_revision: dest.revision,
        message_id: props.pick?.messageId,
      },
    })
    emit('saved', dest.jobId, dest.lineId)
  } catch (e) {
    error.value = message(e)
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  if (!props.target) await jobs()
  if (!props.pick && code.value) await check()
})
</script>
<template>
  <Modal title="Xác nhận mã HS" @close="emit('close')" :busy="busy">
    <div class="stack">
      <div v-if="!pick" class="inline-form">
        <label
          >Mã HS<input
            maxlength="8"
            inputmode="numeric"
            v-model="code"
            placeholder="Nhập mã 8 số"
            :disabled="busy"
            @keydown.enter.prevent="check" /></label
        ><button class="secondary" :disabled="busy" @click="check">Tra mã</button>
      </div>
      <article v-if="candidate" class="subbox">
        <b>{{ candidate.code }}</b>
        <p>{{ candidate.description }}</p>
        <a
          v-if="candidate.source.startsWith('https://g7.cdnchinhphu.vn/')"
          target="_blank"
          rel="noopener noreferrer"
          :href="candidate.source"
          >{{ candidate.release }}<ArrowUpRight :size="15"
        /></a>
      </article>
      <template v-if="!target">
        <div class="inline-form">
          <label
            >Tìm hồ sơ<input
              v-model="query"
              placeholder="Mã hoặc tên doanh nghiệp"
              @keydown.enter.prevent="jobs" /></label
          ><button class="secondary" :disabled="busy" @click="jobs">Tìm</button>
        </div>
        <label
          >Hồ sơ<select v-model="jobId" @change="loadJob" :disabled="busy">
            <option value="">Chọn hồ sơ đang sửa</option>
            <option v-for="j in list" :key="j.id" :value="j.id">{{ j.code }} · {{ j.business }}</option>
          </select></label
        >
        <p v-if="!busy && !list.length" class="hint">
          Chưa có hồ sơ phù hợp. Bạn có thể tạo một hồ sơ ở mục Chứng từ.
        </p>
        <label v-if="draft?.lines.length"
          >Dòng hàng<select v-model="lineId">
            <option value="">Chọn một dòng</option>
            <option v-for="line in draft.lines" :key="line.id" :value="line.id">
              {{ line.position }} · {{ line.description || line.item_number }}
            </option>
          </select></label
        >
        <p class="hint" v-else-if="draft">
          Hồ sơ chưa có dòng hàng. Hãy chọn hóa đơn hoặc thêm dòng trong bản nháp.
        </p>
      </template>
      <p v-if="choice" class="subbox">{{ choice.label }} · {{ choice.description }}</p>
      <label
        >Căn cứ xác nhận<textarea
          v-model="reason"
          maxlength="650"
          placeholder="Đặc tính hàng hoặc tài liệu đã đối chiếu"
          rows="2"
        />
      </label>
      <p class="error" role="alert" v-if="error">{{ error }}</p>
      <div class="actions">
        <button class="secondary" @click="emit('close')" :disabled="busy">Hủy</button
        ><button
          class="primary"
          :disabled="busy || !candidate || !choice || reason.trim().length < 3"
          @click="submit"
        >
          <LoaderCircle v-if="busy" class="spin" :size="16" />Xác nhận cho dòng này
        </button>
      </div>
    </div>
  </Modal>
</template>
