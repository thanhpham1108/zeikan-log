<script setup lang="ts">
import { computed, ref } from 'vue'
import { AlertTriangle, ArrowRight, Check, FileText, PackageCheck, Ship, Warehouse } from '@lucide/vue'
import freight from '../assets/freight.webp'

defineProps<{ index: number }>()
const corrected = ref(false)
const chosen = ref(0)
const examples = [
  {
    name: 'Áo phông',
    code: '61091010',
    details: 'Áo phông nam dệt kim, bằng bông',
  },
  {
    name: 'Arabica',
    code: '09011120',
    details: 'Cà phê Arabica chưa rang, chưa khử caffein',
  },
  {
    name: 'Robusta',
    code: '09011130',
    details: 'Cà phê Robusta chưa rang, chưa khử caffein',
  },
]
const product = computed(() => examples[chosen.value])
</script>

<template>
  <div class="solution-preview" :class="{ journey: index === 2 }">
    <div v-if="index === 0" class="demo-sheet">
      <div class="demo-label"><FileText :size="19" />Hồ sơ mẫu<span>MẪU-01</span></div>
      <h3>Đối chiếu số lượng</h3>
      <p>Áo phông nam bằng bông</p>
      <dl>
        <div>
          <dt>Hóa đơn thương mại</dt>
          <dd>30 chiếc</dd>
        </div>
        <div>
          <dt>Phiếu đóng gói</dt>
          <dd>{{ corrected ? '30' : '32' }} chiếc</dd>
        </div>
      </dl>
      <p class="demo-flag" :class="{ matched: corrected }" role="status">
        <Check v-if="corrected" :size="18" /><AlertTriangle v-else :size="17" />
        {{ corrected ? 'Hai chứng từ đã khớp số lượng.' : 'Lệch 2 chiếc. Cần xác nhận lại.' }}
      </p>
      <button @click="corrected = !corrected">
        {{ corrected ? 'Xem bản ban đầu' : 'Thử phiếu đóng gói đã sửa' }}
        <ArrowRight :size="16" />
      </button>
    </div>
    <div v-else-if="index === 1" class="demo-sheet hs-example">
      <div class="demo-label">Ví dụ tra cứu<span>AHTN 2022</span></div>
      <h3>Chọn mặt hàng mẫu</h3>
      <div class="demo-picks">
        <button
          v-for="(item, i) in examples"
          :key="item.code"
          :aria-pressed="chosen === i"
          @click="chosen = i"
        >
          {{ item.name }}
        </button>
      </div>
      <div aria-live="polite" class="demo-hs-result">
        <p>{{ product.details }}</p>
        <strong>Mã HS {{ product.code }}</strong>
      </div>
      <p class="demo-note">
        Ví dụ minh họa theo danh mục Việt Nam. Cần xác nhận đặc tính thực tế trước khi khai.
      </p>
    </div>
    <template v-else>
      <img :src="freight" alt="" />
      <div class="demo-journey">
        <span>Lộ trình minh họa</span>
        <div class="demo-stops">
          <span><Warehouse />Kho hàng</span>
          <ArrowRight :size="16" />
          <span><Ship />Cảng biển</span>
          <ArrowRight :size="16" />
          <span><PackageCheck />Giao hàng</span>
        </div>
      </div>
    </template>
  </div>
</template>
