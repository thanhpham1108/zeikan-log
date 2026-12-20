<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { ArrowLeft, ArrowRight, Eye, EyeOff, FileKey2, LoaderCircle } from '@lucide/vue'
import Brand from './components/Brand.vue'
import Desk from './components/Desk.vue'
import { api, hasSession, setSession, message, type S } from './api'
const user = ref<S['Account']>()
const restoring = ref(hasSession())
const busy = ref(false)
const workspace = ref('zeikan'),
  username = ref(''),
  password = ref(''),
  visible = ref(false)
const problem = ref('')
function expired() {
  password.value = ''
  visible.value = false
  user.value = undefined
  problem.value = 'Phiên làm việc đã hết hạn. Vui lòng đăng nhập lại.'
}
onMounted(async () => {
  window.addEventListener('zeikan:expired', expired)
  if (restoring.value) {
    try {
      user.value = await api<S['Account']>('/auth/me')
    } catch (e) {
      if (hasSession()) problem.value = message(e)
    } finally {
      restoring.value = false
    }
  }
})
onBeforeUnmount(() => window.removeEventListener('zeikan:expired', expired))
function fill(raw: string) {
  try {
    const data = JSON.parse(raw)
    if (![data.workspace, data.username, data.password].every((v) => typeof v === 'string' && v.length > 0))
      throw Error()
    workspace.value = data.workspace.trim()
    username.value = data.username.trim()
    password.value = data.password
    visible.value = false
    problem.value = ''
  } catch {
    problem.value = 'Tệp đăng nhập cần có workspace, username và password.'
  }
}
function paste(event: ClipboardEvent) {
  const raw = event.clipboardData?.getData('text/plain').trim() || ''
  if (raw.startsWith('{') && raw.includes('"password"')) {
    event.preventDefault()
    fill(raw)
  }
}
async function readLogin(event: Event) {
  const control = event.target as HTMLInputElement
  const file = control.files?.[0]
  if (!file) return
  control.value = ''
  if (file.size > 4096) {
    problem.value = 'Hãy chọn đúng tệp login.json.'
    return
  }
  try {
    fill(await file.text())
  } catch {
    problem.value = 'Không thể đọc tệp đăng nhập.'
  }
}
async function login() {
  if (busy.value) return
  busy.value = true
  problem.value = ''
  try {
    const { access_token } = await api<S['LoginOut']>('/auth/login', {
      body: { workspace: workspace.value.trim(), username: username.value.trim(), password: password.value },
    })
    setSession(access_token)
    password.value = ''
    visible.value = false
    user.value = await api<S['Account']>('/auth/me')
  } catch (e) {
    problem.value = message(e)
  } finally {
    busy.value = false
  }
}
async function logout() {
  if (busy.value) return
  busy.value = true
  problem.value = ''
  try {
    await api<void>('/auth/logout', { body: {} })
  } catch {
    problem.value = 'Đã xóa phiên trên trình duyệt. Máy chủ chưa xác nhận thu hồi phiên.'
  } finally {
    setSession()
    user.value = undefined
    password.value = ''
    username.value = ''
    if (!problem.value) location.replace('#trang-chu')
    busy.value = false
  }
}
</script>
<template>
  <Desk v-if="user" :key="user.id" :user="user" :logging-out="busy" @logout="logout" />
  <div v-else-if="restoring" class="center loading" role="status">
    <LoaderCircle class="spin" /> Đang mở không gian làm việc…
  </div>
  <main v-else class="login-page">
    <section class="login-card">
      <div class="login-art">
        <Brand />
        <div class="art-copy">
          <h1>Chứng từ hải quan<br />và tra cứu <span>mã HS</span></h1>
        </div>
        <img class="port" src="/port.svg" alt="" />
      </div>
      <div class="signin">
        <div class="login-top">
          <Brand /><a href="#trang-chu" class="back-home"><ArrowLeft :size="16" /> Trang chủ</a>
        </div>
        <h2>Đăng nhập</h2>
        <p class="muted">Đăng nhập để thử tạo bản nháp tờ khai.</p>
        <p class="upgrade-info">
          Tính năng tạo tờ khai bằng AI đang được nâng cấp. Hãy dùng chứng từ mẫu để trải nghiệm bản thử
          nghiệm.
        </p>
        <form @submit.prevent="login" @paste="paste">
          <label
            >Đơn vị<input
              v-model="workspace"
              name="workspace"
              autocomplete="organization"
              maxlength="60"
              required
              placeholder="Mã đơn vị"
          /></label>
          <label
            >Tên đăng nhập<input
              v-model="username"
              name="username"
              autocomplete="username"
              maxlength="180"
              required
              placeholder="Nhập tên đăng nhập"
          /></label>
          <label
            >Mật khẩu
            <span class="password">
              <input
                v-model="password"
                :type="visible ? 'text' : 'password'"
                name="password"
                autocomplete="current-password"
                maxlength="256"
                required
                placeholder="Nhập mật khẩu"
              />
              <button
                class="icon"
                type="button"
                :aria-label="visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'"
                @click="visible = !visible"
              >
                <component :is="visible ? EyeOff : Eye" :size="18" />
              </button>
            </span>
          </label>
          <p class="error" role="alert" v-if="problem">{{ problem }}</p>
          <button type="submit" class="primary login-submit" :disabled="busy">
            <LoaderCircle v-if="busy" class="spin" :size="18" />{{ busy ? 'Đang đăng nhập…' : 'Đăng nhập'
            }}<ArrowRight v-if="!busy" :size="18" />
          </button>
          <label class="file-login"
            ><FileKey2 :size="16" />Điền từ tệp login.json<input
              class="sr-only"
              type="file"
              accept=".json,application/json"
              aria-label="Điền từ tệp login.json"
              @change="readLogin"
          /></label>
        </form>
      </div>
    </section>
  </main>
</template>
