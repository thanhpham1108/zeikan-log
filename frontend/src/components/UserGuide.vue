<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref } from 'vue'
import { ArrowUpRight, CirclePlay, Play, ChevronDown, LoaderCircle } from '@lucide/vue'

const chapters = [
  {
    time: 0,
    title: 'Tạo hồ sơ mẫu',
    text: 'Chọn “Thử tạo tờ khai” và đăng nhập. Chọn Nhập khẩu hoặc Xuất khẩu, bấm “Dùng tệp mẫu” rồi “Tạo hồ sơ và gửi 1 tệp”.',
  },
  {
    time: 11,
    title: 'Kiểm tra chứng từ',
    text: 'Mở “Xem nguồn” để so số hóa đơn, số lượng và trị giá. Bấm “Chọn hóa đơn”, ghi lý do xác nhận rồi bổ sung các ô còn thiếu trong “Sửa thông tin”.',
  },
  {
    time: 27,
    title: 'Tra cứu mã HS',
    text: 'Ở dòng hàng, chọn “Hỏi HS Code” và gửi mô tả. Đọc nguồn, so đặc tính hàng rồi chọn “Áp vào dòng” và ghi căn cứ. Nếu đã biết mã, chọn “Nhập mã HS”.',
  },
  {
    time: 39,
    title: 'Hoàn tất bản nháp',
    text: 'Mở “Đối soát”, xử lý các mục bắt buộc rồi chọn “Hoàn tất bản nháp”. Bản nháp chỉ lưu nội bộ. Bạn có thể mở lại để sửa hoặc xem “Lịch sử”.',
  },
]

const player = ref<HTMLVideoElement>()
const clip = ref('')
const loading = ref(false)
const failed = ref(false)
const active = ref(-1)
const controller = new AbortController()
let pendingTime = 0

onBeforeUnmount(() => {
  controller.abort()
  if (clip.value) URL.revokeObjectURL(clip.value)
})

async function playFrom(time: number) {
  const video = player.value
  if (!video) return
  pendingTime = time
  if (video.getBoundingClientRect().top < 96) video.scrollIntoView({ block: 'center' })
  if (loading.value) return
  try {
    if (!clip.value || failed.value) {
      // Pages can return the whole MP4 for byte ranges, leaving only second 0 seekable.
      // Load this small, silent clip once on demand so all chapters work offline afterwards.
      loading.value = true
      failed.value = false
      const response = await fetch('/huong-dan.mp4', { signal: controller.signal })
      if (!response.ok || !response.headers.get('Content-Type')?.startsWith('video/mp4')) {
        throw new Error('Không tải được video')
      }
      const body = await response.blob()
      if (controller.signal.aborted) return
      if (clip.value) URL.revokeObjectURL(clip.value)
      clip.value = URL.createObjectURL(body)
      video.src = clip.value
      loading.value = false
      await nextTick()
    }
    if (video.readyState >= 1) video.currentTime = pendingTime
    video.focus({ preventScroll: true })
    await video.play()
  } catch (error) {
    loading.value = false
    if (!controller.signal.aborted && !(error instanceof DOMException && error.name === 'AbortError')) {
      failed.value = true
    }
  }
}

function syncChapter() {
  const time = player.value?.currentTime ?? 0
  active.value = chapters.filter((c) => c.time <= time).length - 1
}
</script>

<template>
  <section id="huong-dan" class="guide" tabindex="-1" aria-labelledby="guide-heading">
    <div class="intro-width intro-section">
      <p class="section-id">Hướng dẫn sử dụng</p>
      <h2 id="guide-heading">Từ chứng từ đến bản nháp</h2>
      <div class="guide-body">
        <div>
          <div class="guide-screen">
            <video
              ref="player"
              :controls="!!clip && !failed"
              playsinline
              muted
              preload="none"
              aria-label="Hướng dẫn tạo hồ sơ mẫu, tra mã HS và hoàn tất bản nháp"
              aria-describedby="guide-steps"
              @loadedmetadata="player && (player.currentTime = pendingTime)"
              @timeupdate="syncChapter"
              @error="failed = true"
            />
            <button
              v-if="!clip || failed || loading"
              class="guide-cover"
              type="button"
              :disabled="loading"
              :aria-label="
                loading ? 'Đang tải video' : failed ? 'Thử phát lại video' : 'Phát video hướng dẫn, 50 giây'
              "
              @click="playFrom(0)"
            >
              <img src="/huong-dan.webp" loading="lazy" alt="" width="1280" height="720" />
              <span class="play-icon">
                <LoaderCircle v-if="loading" class="spin" :size="30" />
                <Play v-else :size="30" fill="currentColor" />
              </span>
              <span class="duration">00:50</span>
            </button>
          </div>
          <p v-if="loading" class="guide-note" role="status">Đang tải video hướng dẫn…</p>
          <p v-else-if="failed" class="guide-note" role="status">
            Video chưa phát được. Bạn có thể <a href="/huong-dan.mp4" download>tải video</a> hoặc đọc hướng
            dẫn từng bước.
          </p>
          <p v-else class="guide-note">
            Video dùng dữ liệu mẫu. Chọn mốc thời gian để xem từng bước mà không cần đăng nhập.
          </p>
          <details class="guide-example">
            <summary>Dữ liệu điền thử cho hồ sơ nhập khẩu <ChevronDown :size="18" /></summary>
            <p>
              Chỉ dùng ví dụ này với tệp mẫu trong video. Trong “Sửa thông tin”, giữ các giá trị đã khớp với
              hóa đơn và bổ sung ô còn thiếu.
            </p>
            <dl>
              <dt>Khai báo</dt>
              <dd>Ngày 19/12/2026, cơ quan “Hải quan mẫu”.</dd>
              <dt>Bên xuất</dt>
              <dd>Sample Trading, Đường số 1, SG.</dd>
              <dt>Bên nhập</dt>
              <dd>Sample Retail, Đường số 2, VN. Mã DEMO-NK.</dd>
              <dt>Hóa đơn</dt>
              <dd>Thương mại, điều kiện FOB, tổng trị giá 360 USD.</dd>
              <dt>Vận chuyển</dt>
              <dd>
                Tàu Demo Ship từ Singapore đến Cát Lái, dự kiến đến 30/12/2026. Mã kho KHO-01. Vận đơn chính
                DEMO-BL-10.
              </dd>
              <dt>Đóng gói</dt>
              <dd>2 kiện CTN, trọng lượng cả bì 7 KG.</dd>
              <dt>Giả định</dt>
              <dd>Riêng bài tập này, chọn “Không” cho container, giấy phép và chứng nhận xuất xứ.</dd>
            </dl>
            <p>
              Ghi lý do chỉnh sửa rồi lưu. Ở phần mã HS, đối chiếu áo thun nam dệt kim bằng bông với ví dụ
              trong video trước khi xác nhận.
            </p>
          </details>
          <a href="#/chung-tu" class="guide-link">Thử tạo tờ khai <ArrowUpRight :size="17" /></a>
        </div>
        <ol id="guide-steps">
          <li
            v-for="(chapter, i) in chapters"
            :key="chapter.time"
            :class="{ current: active === i && !failed }"
          >
            <button
              type="button"
              :aria-current="active === i && !failed ? 'step' : undefined"
              @click="playFrom(chapter.time)"
            >
              <span>{{ chapter.title }}</span><span class="time"
                ><CirclePlay :size="16" />00:{{ String(chapter.time).padStart(2, '0') }}</span
              >
            </button>
            <p>{{ chapter.text }}</p>
          </li>
        </ol>
      </div>
      <p class="guide-tip">
        <strong>Chỉ cần tra mã HS?</strong> Sau khi đăng nhập, mở mục “HS Code” ở thanh bên. Nhập mã hoặc mô
        tả tên hàng, chất liệu và công dụng. Bạn có thể tra cứu trước khi tạo hồ sơ.
      </p>
    </div>
  </section>
</template>

<style scoped>
.guide {
  color: #fff;
  background: var(--night);
}
.guide .section-id {
  color: #ffac83;
}
.guide-body {
  display: grid;
  grid-template-columns: minmax(0, 1.44fr) minmax(0, 1fr);
  gap: clamp(36px, 5vw, 84px);
  margin-top: 42px;
}
.guide-screen {
  position: relative;
  background: #061b2d;
  aspect-ratio: 16 / 9;
  border-radius: 14px;
  overflow: hidden;
}
.guide-screen :focus-visible {
  outline-offset: -4px;
}
video,
.guide-cover,
.guide-cover img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}
.guide-cover,
.guide-cover::after {
  position: absolute;
  inset: 0;
}
.guide-cover::after {
  content: '';
  background: linear-gradient(125deg, #06243e14, #02162840 73%, #000f1f65);
}
.play-icon,
.duration {
  position: absolute;
  z-index: 1;
  display: grid;
  place-items: center;
}
.play-icon {
  inset: 0;
  margin: auto;
  width: clamp(55px, 5vw, 76px);
  aspect-ratio: 1;
  padding-left: 4px;
  border-radius: 50%;
  background: #da420e;
  box-shadow: 0 6px 26px #08213c4d;
}
.guide-cover:hover .play-icon {
  background: #b8390c;
}
.duration {
  bottom: 5%;
  right: 3%;
  background: #03182de0;
  padding: 5px 10px;
  border-radius: 5px;
  font-size: 14px;
  font-weight: 600;
}
.guide-note,
.guide-tip,
li p {
  color: #cbdce9;
  line-height: 1.58;
  font-size: clamp(14px, 1vw, 16px);
}
.guide-note {
  margin: 20px 0 14px;
  max-width: 58ch;
}
.guide-link {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  font-weight: 620;
  min-height: 38px;
}
.guide-note a,
.guide-link:hover {
  text-underline-offset: 4px;
  text-decoration: underline;
}
.guide-example {
  margin: 0 0 10px;
  font-size: 14px;
  color: #d8e6f1;
}
.guide-example summary {
  display: flex;
  width: fit-content;
  align-items: center;
  gap: 8px;
  min-height: 40px;
  list-style: none;
  cursor: pointer;
  color: #ffac83;
  font-weight: 610;
}
.guide-example summary::-webkit-details-marker {
  display: none;
}
.guide-example[open] summary svg {
  transform: rotate(180deg);
}
.guide-example dl {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  margin: 14px 0;
  gap: 8px 15px;
}
.guide-example dt {
  color: white;
  font-weight: 630;
}
.guide-example dd {
  margin: 0;
}
ol {
  margin: 0;
  padding: 0;
  list-style: none;
}
li {
  border-top: 1px solid #426079;
  padding: 0 0 16px;
}
li.current {
  border-color: #ff8e56;
}
li button {
  width: 100%;
  text-align: left;
  justify-content: space-between;
  padding: 15px 0 7px;
  font-size: clamp(17px, 1.3vw, 22px);
  font-weight: 620;
}
.time {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}
li button:hover,
li.current button,
.time {
  color: #ffac83;
}
.guide-tip {
  padding-top: 22px;
  margin-top: 18px;
  border-top: 1px solid #426079;
}
.guide-tip strong {
  color: white;
  margin-right: 5px;
}
@media (max-width: 990px) {
  .guide-body {
    grid-template-columns: 1fr;
    margin-top: 28px;
    gap: 22px;
  }
  .guide-note {
    max-width: none;
    margin: 14px 0 5px;
  }
  .guide-tip {
    margin-top: 4px;
  }
}
</style>
