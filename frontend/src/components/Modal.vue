<script setup lang="ts">
import { onMounted, ref, onBeforeUnmount } from 'vue'
import { X } from '@lucide/vue'
defineProps<{ title: string; wide?: boolean; busy?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const element = ref<HTMLDialogElement>()
onMounted(() => element.value?.showModal())
onBeforeUnmount(() => element.value?.close())
</script>
<template>
  <dialog ref="element" :aria-label="title" :class="{ wide }" @cancel.prevent="!busy && emit('close')">
    <header class="dialog-head">
      <h2>{{ title }}</h2>
      <button
        class="icon"
        type="button"
        title="Đóng"
        aria-label="Đóng"
        :disabled="busy"
        @click="emit('close')"
      >
        <X :size="20" />
      </button>
    </header>
    <div class="dialog-body"><slot /></div>
  </dialog>
</template>
