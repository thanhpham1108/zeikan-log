<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  ChevronDown,
  CirclePlay,
  MapPin,
  Menu,
  Minus,
  Plus,
  X,
  Files,
  ScanSearch,
  Truck,
} from '@lucide/vue'
import Brand from '../shared/Brand.vue'
import SolutionPreview from './SolutionPreview.vue'
import UserGuide from './UserGuide.vue'
import harbor from '../assets/harbor.webp'
import customs from '../assets/customs.webp'
import freight from '../assets/freight.webp'
import caiMep from '../assets/cai-mep.webp'
import '../introduction.css'

const navigation = [
  { id: 'trang-chu', label: 'Trang chủ' },
  { id: 'giai-phap', label: 'Giải pháp' },
  { id: 'huong-dan', label: 'Hướng dẫn' },
  { id: 've-zeikan', label: 'Về ZEIKAN' },
  { id: 'hoi-dap', label: 'Hỏi đáp' },
]
const slides = [
  {
    image: harbor,
    port: 'Cảng Hải Phòng, Việt Nam',
    city: 'Hải Phòng',
    credit: 'https://unsplash.com/photos/a-large-ship-in-the-water-2JNNpq4nGls',
    label: 'Công nghệ xuất nhập khẩu',
    title: ['Giải pháp logistics', 'cho doanh nghiệp'],
    text: 'Tra cứu mã HS, đối chiếu chứng từ và chuẩn bị tờ khai hải quan trên cùng một nền tảng.',
    action: 'Khám phá giải pháp',
    link: '#giai-phap',
  },
  {
    image: customs,
    port: 'Cảng Barcelona, Tây Ban Nha',
    city: 'Barcelona',
    credit:
      'https://www.pexels.com/photo/aerial-photography-of-blue-and-red-cargo-containers-on-a-pier-4570835/',
    label: 'Nghiệp vụ hải quan',
    title: ['Từ chứng từ', 'đến tờ khai'],
    text: 'Kiểm tra từng dòng hàng trên hóa đơn, đối chiếu số lượng với phiếu đóng gói và tìm lại ô dữ liệu gốc khi cần.',
    action: 'Xem hồ sơ mẫu',
    link: '#chung-tu-ai',
  },
  {
    image: freight,
    port: 'Cảng Seattle, Hoa Kỳ',
    city: 'Seattle',
    credit: 'https://www.pexels.com/photo/parked-trucks-and-cargo-containers-on-port-13766346/',
    label: 'Định hướng phát triển',
    title: ['Kết nối từng chặng', 'vận chuyển'],
    text: 'ZEIKAN đang hướng tới việc kết nối thông tin vận tải với hồ sơ hải quan để các bộ phận cùng theo dõi một lô hàng.',
    action: 'Xem định hướng',
    link: '#van-chuyen',
  },
]
const solutions = [
  {
    id: 'chung-tu-ai',
    icon: Files,
    title: 'Chứng từ hải quan',
    text: 'Xem cách ZEIKAN phát hiện chênh lệch giữa hóa đơn và phiếu đóng gói trước khi lập bản nháp.',
  },
  {
    id: 'ma-hs',
    icon: ScanSearch,
    title: 'Tra cứu mã HS',
    text: 'Chọn một mặt hàng mẫu để xem đặc tính nào giúp thu hẹp nhóm mã. Người khai xác nhận mã cho từng dòng hàng.',
  },
  {
    id: 'van-chuyen',
    icon: Truck,
    title: 'Theo dõi lô hàng',
    text: 'Trong kế hoạch phát triển, bộ phận chứng từ và đội giao nhận sẽ cùng theo dõi lịch tàu, thời điểm cập cảng và giao hàng.',
  },
]
const questions = [
  [
    'ZEIKAN phù hợp với doanh nghiệp nào?',
    'ZEIKAN được thiết kế cho doanh nghiệp xuất nhập khẩu, công ty giao nhận và đại lý hải quan. Bản thử nghiệm tập trung vào các lô hàng đường biển nhập và xuất tại Việt Nam.',
  ],
  [
    'Tôi có thể xem gì khi chưa đăng nhập?',
    'Bạn có thể xem video hướng dẫn, đối chiếu hồ sơ mẫu và thử các ví dụ về mã HS ngay trên trang này. Chọn “Thử tạo tờ khai” khi muốn đăng nhập vào không gian làm việc riêng.',
  ],
  [
    'Tôi có thể tải chứng từ thật lên bản thử nghiệm không?',
    'Vui lòng chỉ dùng tệp mẫu. Tính năng tạo tờ khai bằng AI đang được nâng cấp. Sau khi đăng nhập, chọn “Dùng tệp mẫu” để thử tạo một hồ sơ mà không cần cung cấp dữ liệu khách hàng.',
  ],
  [
    'ZEIKAN có tự gửi tờ khai đến cơ quan hải quan không?',
    'Không. ZEIKAN hỗ trợ chuẩn bị bản nháp để người khai kiểm tra. Mã HS và các thông tin gợi ý cần được đối chiếu với hàng hóa, chứng từ và quy định áp dụng trước khi sử dụng.',
  ],
]

const current = ref(0)
const slide = computed(() => slides[current.value])
const activeSection = ref('trang-chu')
const selected = ref(0)
const menu = ref<'solutions' | 'mobile' | null>(null)
const nav = ref<HTMLElement>()
const mobileButton = ref<HTMLButtonElement>()
const trial = 'Thử tạo tờ khai'
function closeOutside(e: Event) {
  if (e.target instanceof Node && !nav.value?.contains(e.target)) menu.value = null
}
function closeMenu() {
  if (!menu.value) return
  const button = {
    solutions: nav.value?.querySelector<HTMLButtonElement>('.nav-trigger'),
    mobile: mobileButton.value,
  }[menu.value]
  menu.value = null
  button?.focus()
}
function toggle(value: NonNullable<typeof menu.value>) {
  menu.value = menu.value === value ? null : value
}
function changeSlide(advance: number) {
  current.value = (current.value + advance + slides.length) % slides.length
}
let start: Touch | undefined
function swipe(e: TouchEvent) {
  const end = e.changedTouches[0]
  if (start && end?.identifier === start.identifier) {
    const dx = end.clientX - start.clientX
    if (Math.abs(dx) > Math.max(52, Math.abs(end.clientY - start.clientY) * 1.5)) {
      changeSlide(dx < 0 ? 1 : -1)
    }
  }
  start = undefined
}
function trackSection() {
  const threshold = (nav.value?.offsetHeight ?? 0) + 90
  const visible = navigation.filter(
    ({ id }) => (document.getElementById(id)?.getBoundingClientRect().top ?? Infinity) <= threshold,
  )
  activeSection.value =
    window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2
      ? 'hoi-dap'
      : (visible.at(-1)?.id ?? 'trang-chu')
}
function followLink(smooth = true) {
  const name = location.hash.slice(1)
  const index = solutions.findIndex((item) => item.id === name)
  const id = index >= 0 ? 'giai-phap' : name
  if (!navigation.some((item) => item.id === id)) return
  if (id === 'giai-phap') selected.value = Math.max(0, index)
  if (id === 'trang-chu') current.value = 0
  const motion = smooth && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const section = document.getElementById(id)
  section?.scrollIntoView({ behavior: motion ? 'smooth' : 'instant' })
  return section
}
function hashChanged() {
  menu.value = null
  followLink()
}
function onLink(event: MouseEvent) {
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return
  menu.value = null
  const hash = (event.currentTarget as HTMLAnchorElement).hash
  event.preventDefault()
  if (hash !== location.hash) history.pushState(null, '', hash)
  followLink()?.focus({ preventScroll: true })
}
function selectSolution(index: number) {
  selected.value = index
  history.replaceState(null, '', '#' + solutions[index].id)
}
onMounted(() => {
  followLink(false)
  trackSection()
  document.addEventListener('pointerdown', closeOutside)
  document.addEventListener('focusin', closeOutside)
  window.addEventListener('hashchange', hashChanged)
  window.addEventListener('scroll', trackSection, { passive: true })
  window.addEventListener('resize', trackSection)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', closeOutside)
  document.removeEventListener('focusin', closeOutside)
  window.removeEventListener('hashchange', hashChanged)
  window.removeEventListener('scroll', trackSection)
  window.removeEventListener('resize', trackSection)
})
</script>

<template>
  <div class="intro">
    <a href="#giai-phap" class="skip-to" @click="onLink">Đến phần giải pháp</a>
    <header class="intro-header" ref="nav" @keydown.esc="closeMenu">
      <div class="intro-width header-row">
        <a class="brand-home" href="#trang-chu" @click="onLink" aria-label="ZEIKAN"><Brand /></a>
        <nav class="intro-nav" :class="{ expanded: menu === 'mobile' }" aria-label="Điều hướng chính">
          <template v-for="item in navigation" :key="item.id">
            <div v-if="item.id === 'giai-phap'" class="menu-holder">
              <button
                class="nav-trigger"
                :class="{ 'is-here': activeSection === item.id }"
                :aria-expanded="menu === 'solutions'"
                @click="toggle('solutions')"
              >
                {{ item.label }} <ChevronDown :size="15" />
              </button>
              <div v-if="menu === 'solutions'" class="menu-panel">
                <a v-for="solution in solutions" :key="solution.id" :href="'#' + solution.id" @click="onLink">
                  <component :is="solution.icon" :size="19" />{{ solution.title }}
                </a>
              </div>
              <a class="mobile-solutions" href="#giai-phap" @click="onLink">{{ item.label }}</a>
            </div>
            <a
              v-else
              :href="'#' + item.id"
              :aria-current="activeSection === item.id ? 'location' : undefined"
              @click="onLink"
              >{{ item.label }}</a
            >
          </template>
        </nav>
        <div class="header-actions">
          <a href="#/chung-tu" class="intro-button header-trial">{{ trial }}<ArrowUpRight :size="18" /></a>
          <button
            ref="mobileButton"
            class="intro-nav-toggle"
            aria-label="Trình đơn"
            :aria-expanded="menu === 'mobile'"
            @click="toggle('mobile')"
          >
            <component :is="menu === 'mobile' ? X : Menu" :size="25" />
          </button>
        </div>
      </div>
    </header>

    <main>
      <section
        id="trang-chu"
        tabindex="-1"
        class="hero"
        aria-label="Giới thiệu ZEIKAN"
        aria-roledescription="trình chiếu"
        @touchstart.passive="start = $event.touches.length === 1 ? $event.touches[0] : undefined"
        @touchend.passive="swipe"
        @touchcancel="start = undefined"
      >
        <div class="hero-landscape" aria-hidden="true">
          <img
            v-for="(item, i) in slides"
            :key="item.image"
            :src="item.image"
            alt=""
            :fetchpriority="i ? 'low' : 'high'"
            :class="{ visible: current === i }"
          />
        </div>
        <div class="intro-width hero-inner">
          <div aria-live="polite" aria-atomic="true" class="hero-copy">
            <div :key="current" class="hero-message">
              <p class="section-id">{{ slide.label }}</p>
              <h1>{{ slide.title[0] }}<br />{{ slide.title[1] }}<span>.</span></h1>
              <p class="summary">{{ slide.text }}</p>
            </div>
            <div class="hero-links">
              <a :href="slide.link" class="intro-button hero-action" @click="onLink"
                >{{ slide.action }}<ArrowDown :size="19"
              /></a>
              <a class="hero-guide" href="#huong-dan" @click="onLink">
                <CirclePlay :size="21" /> Xem hướng dẫn
              </a>
            </div>
          </div>
          <div class="hero-controls">
            <button aria-label="Trang trước" @click="changeSlide(-1)">
              <ArrowLeft :size="20" />
            </button>
            <button aria-label="Trang tiếp theo" @click="changeSlide(1)">
              <ArrowRight :size="20" />
            </button>
            <div class="slide-count">
              <strong>0{{ current + 1 }}</strong>
              <div class="slide-progress">
                <span :style="{ width: ((current + 1) / slides.length) * 100 + '%' }"></span>
              </div>
              <span>0{{ slides.length }}</span>
            </div>
            <a
              class="port-credit"
              :href="slide.credit"
              target="_blank"
              rel="noopener noreferrer"
              :aria-label="'Nguồn ảnh · ' + slide.port"
            >
              <MapPin :size="17" /><span class="port-name">{{ slide.port }}</span
              ><span class="port-city">{{ slide.city }}</span>
            </a>
          </div>
        </div>
      </section>

      <section id="giai-phap" tabindex="-1" class="intro-width intro-section solutions">
        <div class="intro-heading">
          <p class="section-id">Giải pháp</p>
          <h2>Công cụ cho từng lô hàng</h2>
        </div>
        <div class="solutions-body">
          <div class="solution-list">
            <div
              v-for="(item, i) in solutions"
              :key="item.id"
              class="solution"
              :class="{ chosen: selected === i }"
            >
              <h3>
                <button
                  :aria-expanded="selected === i"
                  :aria-controls="'detail-' + item.id"
                  @click="selectSolution(i)"
                >
                  <component :is="item.icon" :size="27" />{{ item.title
                  }}<ArrowRight :size="22" class="solution-go" />
                </button>
              </h3>
              <div v-show="selected === i" :id="'detail-' + item.id" class="solution-description">
                <p>{{ item.text }}</p>
                <a v-if="!i" href="#/chung-tu">{{ trial }} <ArrowUpRight :size="17" /></a>
                <p v-if="i === 2" class="coming">Định hướng phát triển</p>
              </div>
            </div>
          </div>
          <SolutionPreview :index="selected" />
        </div>
      </section>

      <UserGuide />

      <section id="ve-zeikan" tabindex="-1" class="about">
        <div class="intro-width about-body intro-section">
          <figure>
            <img :src="caiMep" loading="lazy" alt="Tàu container tại cảng Cái Mép lúc hoàng hôn" />
            <figcaption>
              <a
                href="https://www.pexels.com/photo/cai-mep-international-container-terminal-at-sunset-36469801/"
                target="_blank"
                rel="noopener noreferrer"
                ><MapPin :size="16" /> Cảng Cái Mép, Việt Nam</a
              >
            </figcaption>
          </figure>
          <div>
            <p class="section-id">Về ZEIKAN</p>
            <h2>Một lô hàng, nhiều đội ngũ</h2>
            <p>
              Khi số lượng trên hóa đơn khác phiếu đóng gói, người lập tờ khai cần biết con số nào đã thay đổi
              và tìm ai để xác nhận.
            </p>
            <p>
              ZEIKAN giúp doanh nghiệp xuất nhập khẩu, đại lý hải quan và đội giao nhận đối chiếu từng thông
              tin với chứng từ gốc. Từ bước chuẩn bị hồ sơ, chúng tôi hướng tới kết nối cả lịch vận tải và
              tiến độ giao hàng.
            </p>
          </div>
        </div>
      </section>

      <section id="hoi-dap" tabindex="-1" class="intro-width intro-section faq-block">
        <div class="intro-heading">
          <p class="section-id">Hỏi đáp</p>
          <h2>Câu hỏi thường gặp</h2>
        </div>
        <div class="intro-questions">
          <details v-for="([question, answer], i) in questions" :key="i">
            <summary>{{ question }} <Plus :size="22" /><Minus :size="22" /></summary>
            <p>{{ answer }}</p>
          </details>
        </div>
      </section>
    </main>
    <footer class="intro-footer">
      <div class="intro-width footer-row">
        <a href="#trang-chu" class="brand-home" aria-label="ZEIKAN" @click="onLink"><Brand /></a>
        <span>© {{ new Date().getFullYear() }} ZEIKAN</span>
        <a href="#trang-chu" @click="onLink">Về đầu trang <ArrowUp :size="17" /></a>
      </div>
    </footer>
  </div>
</template>
