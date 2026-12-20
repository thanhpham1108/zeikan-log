<script setup lang="ts">
import {
  ArrowLeft,
  ArrowUp,
  Check,
  Copy,
  ExternalLink,
  FileText,
  LoaderCircle,
  Search,
  X,
} from "@lucide/vue";
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { api, message, type HSTarget, type S } from "../api";

const props = defineProps<{
  conversationId: string;
  target: HSTarget | null;
  canEdit: boolean;
}>();

const emit = defineEmits<{
  conversation: [id: string];
  changed: [];
  apply: [selection: { entry: S["Entry"]; messageId: string }];
  cancelTarget: [];
  backToLine: [];
}>();

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  candidates: S["Entry"][];
  questions: string[];
};

const examples = [
  "Áo thun cotton dệt kim cho nữ",
  "Vải dệt thoi bằng polyester",
  "Tra mã HS 0101.21.00",
];
const pageSize = 100;
const maxLength = 2400;
const followUpPrefix = "Bổ sung: ";
const officialHosts = new Set([
  "g7.cdnchinhphu.vn",
  "congbao.chinhphu.vn",
  "congbaocdn.chinhphu.vn",
]);

const viewId = ref<string>();
const thread = ref<ChatMessage[]>([]);
const question = ref("");
const pendingQuestion = ref("");
const pendingView = ref(-1);
const viewVersion = ref(0);
const selectedPrompt = ref("");
const sending = ref(false);
const loading = ref(false);
const loadError = ref("");
const sendError = ref("");
const copyError = ref("");
const copied = ref("");
const scrollPanel = ref<HTMLElement | null>(null);
const field = ref<HTMLTextAreaElement | null>(null);
let loadRequest: AbortController | undefined;
let prefilledQuestion = "";
let disposed = false;

const visiblePending = computed(() =>
  pendingView.value === viewVersion.value ? pendingQuestion.value : "",
);
const canSend = computed(
  () =>
    !sending.value &&
    !loading.value &&
    !loadError.value &&
    question.value.trim().length > 0 &&
    question.value.trim() !== followUpPrefix.trim() &&
    question.value.length <= maxLength,
);

function isEntry(value: unknown): value is S["Entry"] {
  return (
    typeof value === "object" &&
    value !== null &&
    "code" in value &&
    typeof value.code === "string" &&
    /^[0-9]{8}$/.test(value.code) &&
    "description" in value &&
    typeof value.description === "string" &&
    "source" in value &&
    typeof value.source === "string" &&
    "release" in value &&
    typeof value.release === "string"
  );
}

function messageFromApi(record: S["Msg"]): ChatMessage | null {
  if (record.role !== "user" && record.role !== "assistant") return null;
  const { candidates, questions } = record.detail;
  return {
    id: record.id,
    role: record.role,
    content: record.content,
    candidates: Array.isArray(candidates) ? candidates.filter(isEntry) : [],
    questions: Array.isArray(questions)
      ? questions.filter((item): item is string => typeof item === "string")
      : [],
  };
}

function officialSource(source: string): string | undefined {
  try {
    const url = new URL(source);
    if (
      url.protocol === "https:" &&
      officialHosts.has(url.hostname) &&
      !url.port &&
      !url.username &&
      !url.password
    ) {
      return url.href;
    }
  } catch {
    // The source can still be identified by the release text.
  }
  return undefined;
}

async function scrollToLatest() {
  await nextTick();
  if (scrollPanel.value)
    scrollPanel.value.scrollTop = scrollPanel.value.scrollHeight;
}

async function loadThread(id: string) {
  loadRequest?.abort();
  loadError.value = "";
  if (!id) {
    loading.value = false;
    return;
  }

  const request = new AbortController();
  loadRequest = request;
  loading.value = true;
  const loaded: ChatMessage[] = [];
  try {
    // The endpoint pages from oldest to newest and has no total count.
    for (let offset = 0; ; offset += pageSize) {
      const page = await api<S["Msg"][]>(
        `/hs/conversations/${encodeURIComponent(id)}/messages?offset=${offset}&limit=${pageSize}`,
        { signal: request.signal },
      );
      if (request.signal.aborted) return;
      for (const record of page) {
        const item = messageFromApi(record);
        if (item) loaded.push(item);
      }
      if (page.length < pageSize) break;
    }
    thread.value = loaded;
    void scrollToLatest();
  } catch (error) {
    if (!request.signal.aborted) loadError.value = message(error);
  } finally {
    if (loadRequest === request) {
      loading.value = false;
      loadRequest = undefined;
    }
  }
}

watch(
  () => props.conversationId,
  (id) => {
    if (viewId.value === id) return;
    viewId.value = id;
    viewVersion.value += 1;
    thread.value = [];
    selectedPrompt.value = "";
    sendError.value = "";
    copyError.value = "";
    copied.value = "";
    question.value = props.target ? prefilledQuestion : "";
    void loadThread(id);
  },
  { immediate: true },
);

watch(
  () => props.target && `${props.target.draftId}/${props.target.lineId}`,
  () => {
    const previous = prefilledQuestion;
    const description =
      props.target?.description.trim() || props.target?.label.trim();
    prefilledQuestion = description
      ? `Tra mã HS cho ${description}`.slice(0, maxLength)
      : "";
    if (props.target || question.value === previous)
      question.value = prefilledQuestion;
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  loadRequest?.abort();
  viewVersion.value += 1;
  disposed = true;
});

async function send() {
  if (!canSend.value) return;
  const content = question.value.trim();
  const id = viewId.value || null;
  const version = viewVersion.value;
  const body: S["HSAsk"] = { question: content, conversation_id: id };

  sending.value = true;
  sendError.value = "";
  pendingView.value = version;
  pendingQuestion.value = content;
  question.value = "";
  void scrollToLatest();

  try {
    const result = await api<S["Answer"]>("/hs/queries", {
      method: "POST",
      body,
    });
    if (disposed) return;
    if (version === viewVersion.value) {
      selectedPrompt.value = "";
      thread.value.push(
        {
          id: `user-${result.message_id}`,
          role: "user",
          content,
          candidates: [],
          questions: [],
        },
        {
          id: result.message_id,
          role: "assistant",
          content: result.answer,
          candidates: result.candidates,
          questions: result.questions,
        },
      );
      if (!id) {
        // The parent will adopt this ID without replacing the new messages.
        viewId.value = result.conversation_id;
        emit("conversation", result.conversation_id);
      }
      void scrollToLatest();
    } else if (viewId.value === result.conversation_id) {
      void loadThread(result.conversation_id);
    }
    emit("changed");
  } catch (error) {
    if (version === viewVersion.value) {
      question.value ||= content;
      sendError.value = message(error);
    }
  } finally {
    sending.value = false;
    pendingQuestion.value = "";
  }
}

function enter(event: KeyboardEvent) {
  if (event.shiftKey || event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  void send();
}

function fill(text: string) {
  question.value = text;
  sendError.value = "";
  void nextTick(() => field.value?.focus());
}

function fillFollowUp(prompt: string) {
  selectedPrompt.value = prompt;
  if (!question.value.trim()) fill(followUpPrefix);
  else field.value?.focus();
}

async function copyCode(entry: S["Entry"], key: string) {
  copyError.value = "";
  const version = viewVersion.value;
  try {
    await navigator.clipboard.writeText(entry.code);
    if (version === viewVersion.value) copied.value = key;
  } catch {
    if (version === viewVersion.value) {
      copyError.value =
        "Sao chép tự động chưa khả dụng. Bạn có thể bôi đen và sao chép mã.";
    }
  }
}
</script>

<template>
  <section class="hs-chat" aria-label="Chat tra cứu mã HS">
    <header v-if="target" class="target">
      <FileText :size="19" aria-hidden="true" />
      <div class="target-text">
        <strong>Tra mã HS cho dòng hàng</strong>
        <span>{{ target.label }}</span>
      </div>
      <button class="quiet back" type="button" @click="emit('backToLine')">
        <ArrowLeft :size="15" aria-hidden="true" />
        Về dòng hàng
      </button>
      <button
        class="icon dismiss"
        type="button"
        title="Bỏ liên kết với dòng hàng"
        aria-label="Bỏ liên kết với dòng hàng"
        @click="emit('cancelTarget')"
      >
        <X :size="18" aria-hidden="true" />
      </button>
    </header>

    <div ref="scrollPanel" class="messages" :aria-busy="loading">
      <p v-if="loading" class="status" role="status">
        <LoaderCircle class="spin" :size="18" aria-hidden="true" />
        Đang tải hội thoại…
      </p>
      <div v-else-if="loadError" class="status failed">
        <p class="error" role="alert">{{ loadError }}</p>
        <button
          class="secondary"
          type="button"
          @click="loadThread(viewId || '')"
        >
          Tải lại hội thoại
        </button>
      </div>
      <div v-else-if="!thread.length && !visiblePending" class="empty">
        <span class="search-icon"
          ><Search :size="26" aria-hidden="true"
        /></span>
        <h2>Tra cứu mã HS</h2>
        <p>
          Nhập mã HS hoặc mô tả mặt hàng để đối chiếu với danh mục Việt Nam.
        </p>
        <div class="examples" aria-label="Ví dụ câu hỏi">
          <button
            v-for="example in examples"
            :key="example"
            class="secondary"
            type="button"
            @click="fill(example)"
          >
            {{ example }}
          </button>
        </div>
      </div>

      <ol
        v-else
        class="thread"
        role="log"
        aria-label="Nội dung hội thoại"
        aria-live="polite"
      >
        <li v-for="item in thread" :key="item.id" :class="['turn', item.role]">
          <span class="speaker">{{
            item.role === "user" ? "Bạn" : "Tra cứu HS"
          }}</span>
          <p class="bubble">{{ item.content }}</p>

          <ul
            v-if="item.candidates.length"
            class="candidates"
            aria-label="Mã HS để đối chiếu"
          >
            <li
              v-for="entry in item.candidates"
              :key="entry.code"
              class="candidate"
            >
              <div class="candidate-header">
                <strong class="code">{{ entry.code }}</strong>
                <button
                  class="quiet copy-button"
                  type="button"
                  :aria-label="`Sao chép mã ${entry.code}`"
                  @click="copyCode(entry, item.id + entry.code)"
                >
                  <Check
                    v-if="copied === item.id + entry.code"
                    :size="15"
                    aria-hidden="true"
                  />
                  <Copy v-else :size="15" aria-hidden="true" />
                  {{
                    copied === item.id + entry.code ? "Đã sao chép" : "Sao chép"
                  }}
                </button>
              </div>
              <p class="description">{{ entry.description }}</p>
              <div class="candidate-footer">
                <div class="candidate-source">
                  <span>{{ entry.release }}</span>
                  <a
                    v-if="officialSource(entry.source)"
                    :href="officialSource(entry.source)"
                    target="_blank"
                    rel="noopener noreferrer"
                    :aria-label="`Xem nguồn Công báo của mã ${entry.code} (mở thẻ mới)`"
                  >
                    Nguồn Công báo
                    <ExternalLink :size="12" aria-hidden="true" />
                  </a>
                </div>
                <button
                  v-if="canEdit"
                  class="secondary apply"
                  type="button"
                  @click="emit('apply', { entry, messageId: item.id })"
                >
                  Áp vào dòng
                </button>
              </div>
            </li>
          </ul>

          <div v-if="item.questions.length" class="follow-ups">
            <strong>Thông tin cần bổ sung</strong>
            <button
              v-for="prompt in item.questions"
              :key="prompt"
              class="quiet follow-up"
              type="button"
              @click="fillFollowUp(prompt)"
            >
              {{ prompt }}
            </button>
          </div>
        </li>
        <template v-if="visiblePending">
          <li class="turn user">
            <span class="speaker">Bạn</span>
            <p class="bubble">{{ visiblePending }}</p>
          </li>
          <li class="pending" role="status">
            <LoaderCircle class="spin" :size="16" aria-hidden="true" />
            Đang tra cứu…
          </li>
        </template>
      </ol>
    </div>

    <footer class="composer">
      <p v-if="copyError" class="error" role="alert">{{ copyError }}</p>
      <p v-if="sendError" class="error" role="alert">{{ sendError }}</p>
      <p
        v-if="selectedPrompt"
        id="hs-selected-prompt"
        class="selected-prompt muted"
      >
        {{ selectedPrompt }}
      </p>
      <span class="sr-only" role="status">{{
        copied ? "Đã sao chép mã HS" : ""
      }}</span>
      <form class="input-frame" @submit.prevent="send">
        <label class="sr-only" for="hs-question">Câu hỏi tra cứu mã HS</label>
        <textarea
          id="hs-question"
          ref="field"
          v-model="question"
          :maxlength="maxLength"
          :aria-describedby="selectedPrompt ? 'hs-selected-prompt' : undefined"
          rows="2"
          placeholder="Nhập mã HS hoặc mô tả mặt hàng…"
          @keydown.enter="enter"
        />
        <button class="primary send" type="submit" :disabled="!canSend">
          <LoaderCircle
            v-if="sending"
            class="spin"
            :size="18"
            aria-hidden="true"
          />
          <ArrowUp v-else :size="18" aria-hidden="true" />
          <span>Gửi</span>
        </button>
      </form>
      <p class="keyboard muted">Enter để gửi · Shift + Enter để xuống dòng</p>
    </footer>
  </section>
</template>

<style scoped>
.hs-chat {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  min-height: min(100%, 22rem);
  min-width: 0;
  color: var(--ink);
  background: #fff;
}

.target {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem clamp(0.75rem, 3vw, 1.5rem);
  border-bottom: 1px solid var(--line);
  background: var(--soft, #f7f8fa);
}

.target-text {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 0.1rem;
  overflow-wrap: anywhere;
  font-size: 0.875rem;
}

.target-text span,
.speaker,
.status,
.pending,
.candidate-source {
  color: var(--muted);
}

.back,
.dismiss,
.copy-button,
.send {
  flex: 0 0 auto;
}

.messages {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
  overflow: auto;
  overscroll-behavior-y: contain;
}

.thread,
.composer,
.status,
.empty {
  width: min(100%, 54rem);
  margin-inline: auto;
  padding-inline: clamp(0.75rem, 4vw, 1.75rem);
  box-sizing: border-box;
}

.thread,
.candidates {
  list-style: none;
}

.thread {
  margin-block: 0;
  padding-block: 1.25rem;
}

.empty {
  align-self: center;
  text-align: center;
  padding-block: 2rem;
}

.search-icon {
  display: inline-grid;
  width: 3.25rem;
  height: 3.25rem;
  place-items: center;
  border: 1px solid var(--line);
  border-radius: 0.8rem;
  background: var(--soft, #f7f8fa);
}

.empty h2 {
  margin: 0.9rem 0 0;
  font-size: clamp(1.3rem, 2.5vw, 1.65rem);
}

.empty p {
  margin: 0.5rem 0 1rem;
  color: var(--muted);
}

.examples {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  justify-content: center;
}

.status,
.pending {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.status {
  align-self: flex-start;
  margin-block: 1rem;
}

.failed {
  align-items: flex-start;
  flex-direction: column;
}

.turn {
  display: grid;
  gap: 0.5rem;
  margin-block-end: 1.4rem;
}

.turn.user {
  justify-items: end;
}

.speaker,
.candidate-source,
.keyboard {
  font-size: 0.8125rem;
}

.speaker {
  font-weight: 600;
}

.bubble,
.description {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.55;
}

.user .bubble {
  max-width: min(100%, 38rem);
  padding: 0.65rem 0.85rem;
  border: 1px solid var(--line);
  border-radius: 0.85rem 0.85rem 0.25rem 0.85rem;
  background: var(--soft, #f7f8fa);
}

.candidates {
  display: grid;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
}

.candidate {
  display: grid;
  gap: 0.4rem;
  padding: 0.65rem 0.85rem;
  border: 1px solid var(--line);
  border-radius: 0.65rem;
}

.candidate-header,
.candidate-footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.35rem 0.75rem;
}

.code {
  font-variant-numeric: tabular-nums;
  font-size: 1.025rem;
  letter-spacing: 0.04em;
}

.candidate-source {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0.25rem 0.6rem;
}

.candidate-source a {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 0.15em;
}

.apply {
  color: var(--ink);
}

.follow-ups {
  display: grid;
  justify-items: start;
  gap: 0.3rem;
  margin-block-start: 0.35rem;
  font-size: 0.875rem;
}

.follow-up {
  max-width: 100%;
  text-align: start;
  white-space: normal;
}

.composer {
  flex: 0 0 auto;
  padding-block: 0.55rem 0.75rem;
  background: #fff;
}

.input-frame {
  display: flex;
  align-items: flex-end;
  gap: 0.5rem;
  padding: 0.5rem;
  border: 1px solid var(--line);
  border-radius: 0.75rem;
}

.input-frame:focus-within {
  border-color: var(--accent);
}

.input-frame textarea {
  flex: 1;
  min-width: 0;
  min-height: 2.65rem;
  max-height: 8rem;
  border: 0;
  background: transparent;
  color: inherit;
  padding: 0.25rem;
  resize: vertical;
  font: inherit;
  line-height: 1.4;
}

.input-frame textarea:focus {
  outline: none;
}

.keyboard,
.selected-prompt,
.composer .error {
  margin: 0.35rem 0 0;
}

.selected-prompt {
  margin-bottom: 0.35rem;
  font-size: 0.875rem;
}

.composer .error {
  margin-bottom: 0.35rem;
}

@media (max-width: 600px) {
  .target {
    flex-wrap: wrap;
    gap: 0.35rem 0.55rem;
  }

  .target-text {
    flex-basis: calc(100% - 3rem);
  }

  .back {
    margin-inline-start: auto;
  }

  .candidate {
    padding-inline: 0.6rem;
  }

  .keyboard {
    display: none;
  }
}
</style>
