<script setup lang="ts">
import { defineAsyncComponent, onBeforeUnmount, ref, watch } from 'vue'
import Introduction from './components/Introduction.vue'

// The public site can open without the API or access to the user's session.
const Workspace = defineAsyncComponent(() => import('./Workspace.vue'))
const privateRoute = () => /^#\/(chung-tu|hs-code)(\/|$)/.test(location.hash)
const inWorkspace = ref(privateRoute())
function navigate() {
  inWorkspace.value = privateRoute()
}
window.addEventListener('hashchange', navigate)
onBeforeUnmount(() => window.removeEventListener('hashchange', navigate))
watch(
  inWorkspace,
  (active) => {
    document.title = active ? 'ZEIKAN · Chứng từ và mã HS' : 'ZEIKAN · Giải pháp logistics cho doanh nghiệp'
    if (active) window.scrollTo(0, 0)
  },
  { immediate: true },
)
</script>

<template>
  <Workspace v-if="inWorkspace" />
  <Introduction v-else />
</template>
