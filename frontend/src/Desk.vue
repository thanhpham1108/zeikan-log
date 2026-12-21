<script setup lang="ts">
import { computed, nextTick, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import {
  ChevronLeft,
  ChevronRight,
  FolderOpen,
  CirclePlay,
  Search,
  Plus,
  MessagesSquare,
  Files,
  LogOut,
  MessageSquare,
  Menu,
  X,
  PanelLeftClose,
  PanelLeftOpen,
  LoaderCircle,
  ArrowDownLeft,
  ArrowUpRight,
} from '@lucide/vue'
import { api, message, type S, type HSPick, type HSTarget } from './api'
import { shortDate, statusNames } from './fields'
import Brand from './shared/Brand.vue'
import NewJob from './declarations/NewJob.vue'
import JobView from './declarations/JobView.vue'
import HSChat from './hs/HSChat.vue'
import ConfirmHS from './hs/ConfirmHS.vue'

const props = defineProps<{ user: S['Account']; loggingOut: boolean }>()
const emit = defineEmits<{ logout: [] }>()
const canEdit = computed(() => props.user.role === 'editor')
const mobile = ref(false),
  collapsed = ref(false)
const section = ref<'docs' | 'hs'>('docs')
const jobId = ref(''),
  thread = ref(''),
  tab = ref('files')
const target = ref<HSTarget | null>(null),
  pick = ref<HSPick>(),
  notice = ref('')
const list = ref<S['JobInfo'][]>([]),
  threads = ref<S['ThreadOut'][]>([]),
  stats = ref<S['Dashboard']>()
const status = ref(''),
  q = ref(''),
  dir = ref(''),
  page = ref(1),
  total = ref(0),
  threadPage = ref(1)
const error = ref(''),
  loading = ref(false),
  workspace = ref<HTMLElement>()
let version = 0,
  timer: number | undefined
const lastJob = ref(''),
  recentTab = ref('files')
const focusLine = ref('')
const noticeJob = ref('')
const isDocs = computed(() => section.value === 'docs')
const narrow = window.matchMedia('(max-width: 800px)')
function resetMenu() {
  mobile.value = false
}
const activePage = computed(() => (isDocs.value ? page.value : threadPage.value))
const limit = 15
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i

async function refresh() {
  const token = ++version
  loading.value = true
  error.value = ''
  try {
    if (isDocs.value) {
      const params = new URLSearchParams({ q: q.value.trim(), page: String(page.value), size: String(limit) })
      if (status.value) params.set('status', status.value)
      if (dir.value) params.set('direction', dir.value)
      const [jobs, summary] = await Promise.all([
        api<S['JobPage']>('/jobs?' + params),
        jobId.value ? stats.value : api<S['Dashboard']>('/dashboard'),
      ])
      if (token !== version) return
      list.value = jobs.items
      total.value = jobs.total
      stats.value = summary
    } else {
      const response = await api<S['ThreadOut'][]>(
        '/hs/conversations?offset=' + (threadPage.value - 1) * limit + '&limit=' + (limit + 1),
      )
      if (token !== version) return
      threads.value = response.slice(0, limit)
      total.value = (threadPage.value - 1) * limit + response.length
    }
  } catch (e) {
    if (token === version) error.value = message(e)
  } finally {
    if (token === version) loading.value = false
  }
}
function route() {
  const [, root, id = '', sub = 'files'] = location.hash.split('/')
  const prev = section.value
  const prevJob = jobId.value
  section.value = root === 'hs-code' ? 'hs' : 'docs'
  if (!isDocs.value) thread.value = uuid.test(id) ? id : ''
  else {
    target.value = null
    pick.value = undefined
    jobId.value = uuid.test(id) ? id : ''
    if (noticeJob.value !== jobId.value) notice.value = ''
    if (prev === 'docs') focusLine.value = ''
    tab.value = ['files', 'draft', 'issues', 'history'].includes(sub) ? sub : 'files'
    lastJob.value = jobId.value
    recentTab.value = tab.value
  }
  if (prev !== section.value || (isDocs.value && prevJob && !jobId.value)) {
    total.value = 0
    void refresh()
  }
  mobile.value = false
  nextTick(() => workspace.value?.scrollTo({ top: 0 }))
}
function goJob(id = '', part = 'files', note = '') {
  noticeJob.value = id
  notice.value = note
  location.hash = '/chung-tu' + (id ? '/' + id + '/' + part : '')
  mobile.value = false
}
function goChat(id = '') {
  location.hash = '/hs-code' + (id ? '/' + id : '')
  mobile.value = false
}
function changePage(n: number) {
  if (isDocs.value) page.value += n
  else threadPage.value += n
  refresh()
}
function refreshThreads() {
  threadPage.value = 1
  void refresh()
}
function pickJob(id: string, note: string) {
  page.value = 1
  status.value = ''
  dir.value = ''
  q.value = ''
  if (isDocs.value) goJob(id, 'files', note)
  else {
    jobId.value = lastJob.value = id
    recentTab.value = 'files'
    noticeJob.value = id
    notice.value = note
  }
}
function askHS(t: HSTarget) {
  target.value = t
  goChat()
}
function backToLine() {
  const id = target.value?.jobId
  focusLine.value = target.value?.lineId || ''
  target.value = null
  if (id) goJob(id, 'draft')
}
function applied(id: string, lineId: string) {
  focusLine.value = lineId
  pick.value = undefined
  target.value = null
  goJob(id, 'draft', 'Đã xác nhận mã HS cho dòng hàng.')
}
function clearMessage() {
  notice.value = ''
}
function onEscape(e: KeyboardEvent) {
  if (e.key === 'Escape') mobile.value = false
}
watch([q, dir, status], () => {
  clearTimeout(timer)
  page.value = 1
  timer = window.setTimeout(() => {
    if (isDocs.value) refresh()
  }, 250)
})
onMounted(() => {
  narrow.addEventListener('change', resetMenu)
  window.addEventListener('hashchange', route)
  window.addEventListener('keydown', onEscape)
  route()
  if (isDocs.value) refresh()
})
onBeforeUnmount(() => {
  narrow.removeEventListener('change', resetMenu)
  clearTimeout(timer)
  window.removeEventListener('hashchange', route)
  window.removeEventListener('keydown', onEscape)
  version++
})
</script>

<template>
  <div class="desk" :class="{ collapsed, mobile }">
    <button v-if="mobile" class="overlay" aria-label="Đóng thanh bên" @click="mobile = false"></button>
    <aside class="nav">
      <div class="side-head">
        <a href="#trang-chu" class="brand-home" aria-label="Trang chủ ZEIKAN"><Brand /></a
        ><button class="icon desktop" aria-label="Thu thanh bên" @click="collapsed = true">
          <PanelLeftClose :size="18" /></button
        ><button class="icon mobile-only" aria-label="Đóng" @click="mobile = false"><X :size="20" /></button>
      </div>
      <div class="side-main">
        <nav class="switch" aria-label="Tính năng">
          <button :aria-pressed="isDocs" @click="goJob(lastJob, recentTab)">
            <Files :size="17" />Chứng từ
          </button>
          <button :aria-pressed="!isDocs" @click="goChat(thread)">
            <MessagesSquare :size="17" />HS Code
          </button>
        </nav>
        <button v-if="canEdit || !isDocs" class="nav-new secondary" @click="isDocs ? goJob() : goChat()">
          <Plus :size="18" />{{ isDocs ? 'Tạo hồ sơ mới' : 'Hội thoại mới' }}
        </button>
        <div v-if="isDocs" class="filter-block">
          <label class="searchbox"
            ><Search :size="16" /><input
              v-model="q"
              type="search"
              maxlength="128"
              aria-label="Tìm hồ sơ"
              placeholder="Tìm mã hoặc doanh nghiệp"
          /></label>
          <div class="filters">
            <select v-model="dir" aria-label="Lọc chiều khai báo">
              <option value="">Hai chiều</option>
              <option value="IMPORT">Nhập khẩu</option>
              <option value="EXPORT">Xuất khẩu</option>
            </select>
            <select v-model="status" aria-label="Lọc trạng thái">
              <option value="">Mọi trạng thái</option>
              <option v-for="(label, key) in statusNames" :key="key" :value="key">{{ label }}</option>
            </select>
          </div>
        </div>
        <div class="side-label">
          <span>{{ isDocs ? 'Hồ sơ' : 'Hội thoại' }}</span><LoaderCircle
            v-if="loading"
            class="spin"
            :size="14"
          /><span v-else-if="isDocs">{{ total }}</span>
        </div>
        <p class="error" v-if="error">{{ error }} <button class="quiet" @click="refresh">Thử lại</button></p>
        <div class="recent">
          <template v-if="isDocs">
            <button
              v-for="j in list"
              :key="j.id"
              class="recent-row"
              :class="{ chosen: j.id === jobId }"
              @click="goJob(j.id)"
            >
              <span class="item-symbol" :class="j.direction"
                ><component :is="j.direction === 'IMPORT' ? ArrowDownLeft : ArrowUpRight" :size="16"
              /></span>
              <span class="recent-content"
                ><strong>{{ j.code }}</strong
                ><small>{{ j.business }}</small
                ><small>{{ statusNames[j.status] }} · {{ shortDate(j.updated_at) }}</small></span
              >
            </button>
          </template>
          <template v-else>
            <button
              v-for="t in threads"
              :key="t.id"
              class="recent-row"
              :class="{ chosen: t.id === thread }"
              @click="goChat(t.id)"
            >
              <MessageSquare :size="17" /><span class="recent-content"
                ><strong>{{ t.title }}</strong
                ><small>{{ shortDate(t.created_at) }}</small></span
              >
            </button>
          </template>
          <div v-if="!error && !loading && !(isDocs ? list.length : threads.length)" class="side-empty">
            <component :is="isDocs ? FolderOpen : MessagesSquare" :size="27" />
            <span>{{
              isDocs
                ? q || dir || status
                  ? 'Không tìm thấy hồ sơ phù hợp.'
                  : 'Chưa có hồ sơ nào.'
                : 'Chưa có hội thoại nào.'
            }}</span>
          </div>
        </div>
        <div class="pager" v-if="activePage > 1 || total > limit">
          <button
            class="icon"
            :disabled="loading || activePage === 1"
            aria-label="Trang trước"
            @click="changePage(-1)"
          >
            <ChevronLeft :size="16" /></button
          >Trang {{ activePage
          }}<button
            :disabled="loading || activePage * limit >= total"
            class="icon"
            aria-label="Trang sau"
            @click="changePage(1)"
          >
            <ChevronRight :size="16" />
          </button>
        </div>
      </div>
      <div class="user">
        <span class="avatar">{{ user.username.slice(0, 1).toUpperCase() }}</span>
        <div>
          <b>{{ user.username }}</b><small>{{ canEdit ? 'Người lập tờ khai' : 'Chỉ xem hồ sơ' }}</small>
        </div>
        <button
          class="icon"
          :disabled="loggingOut"
          @click="emit('logout')"
          aria-label="Đăng xuất"
          title="Đăng xuất"
        >
          <LogOut :size="18" />
        </button>
      </div>
    </aside>
    <section class="main-column" :inert="mobile">
      <header class="topbar">
        <button class="icon mobile-only" aria-label="Mở thanh bên" @click="mobile = true">
          <Menu :size="21" />
        </button>
        <button v-if="collapsed" class="icon desktop" aria-label="Mở thanh bên" @click="collapsed = false">
          <PanelLeftOpen :size="19" />
        </button>
        <div class="trail" v-if="!collapsed">
          <component :is="isDocs ? Files : MessagesSquare" :size="16" />
          {{ isDocs ? 'Chứng từ' : 'HS Code' }} <span class="separator">/</span>
          <b>{{
            isDocs
              ? jobId
                ? 'Chi tiết hồ sơ'
                : canEdit
                  ? 'Hồ sơ mới'
                  : 'Danh sách hồ sơ'
              : thread
                ? 'Hội thoại'
                : 'Tra cứu'
          }}</b>
        </div>
        <div class="quick-nav">
          <button class="crumb" :class="{ active: isDocs }" @click="goJob(lastJob, recentTab)">
            Chứng từ
          </button>
          <span class="separator">/</span>
          <button class="crumb" :class="{ active: !isDocs }" @click="goChat(thread)">HS Code</button>
        </div>
        <a
          href="#huong-dan"
          target="_blank"
          rel="noopener noreferrer"
          class="desk-guide"
          aria-label="Hướng dẫn sử dụng (mở thẻ mới)"
          title="Hướng dẫn sử dụng (mở thẻ mới)"
        >
          <CirclePlay :size="18" /><span>Hướng dẫn</span>
        </a>
        <span class="preview-tag">Bản thử nghiệm</span>
      </header>
      <main class="workspace" ref="workspace">
        <NewJob
          v-if="!jobId"
          v-show="isDocs"
          :can-edit="canEdit"
          :stats="stats"
          @open="pickJob"
          @change="refresh"
        />
        <JobView
          v-if="isDocs && jobId"
          :key="jobId"
          :id="jobId"
          :tab="tab"
          :can-edit="canEdit"
          :note="notice"
          :focus-line="focusLine"
          @dismiss="clearMessage"
          @tab="goJob(jobId, $event)"
          @ask="askHS"
          @changed="refresh"
          @new-job="goJob()"
        />
        <HSChat
          v-if="!isDocs"
          :conversation-id="thread"
          :target="target"
          :can-edit="canEdit"
          @conversation="goChat"
          @changed="refreshThreads"
          @apply="pick = $event"
          @cancel-target="target = null"
          @back-to-line="backToLine"
        />
      </main>
    </section>
    <ConfirmHS v-if="pick" :pick="pick" :target="target" @close="pick = undefined" @saved="applied" />
  </div>
</template>
