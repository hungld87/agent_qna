<template>
  <div class="chat-window">
    <!-- Header -->
    <div class="chat-header">
      <span class="chat-title">{{ title }}</span>
      <div class="ws-status" :class="wsReady ? 'connected' : 'disconnected'" :title="wsReady ? 'Đã kết nối' : 'Đang kết nối lại...'">
        <span class="dot" />
        {{ wsReady ? 'Đã kết nối' : 'Đang kết nối...' }}
      </div>
    </div>

    <!-- Messages -->
    <div class="messages-container" ref="scrollEl">
      <!-- Empty state -->
      <div v-if="!messages.length && !isLoading" class="empty-state">
        <div class="empty-icon">🤖</div>
        <h2>AI Agent sẵn sàng</h2>
        <p>Nhập câu hỏi hoặc đính kèm file để bắt đầu</p>
        <div class="suggestions">
          <button
            v-for="s in suggestions"
            :key="s"
            class="suggestion-chip"
            @click="$emit('send', { text: s, file: null, filename: null })"
          >{{ s }}</button>
        </div>
      </div>

      <!-- Message list -->
      <div class="messages-inner">
        <MessageBubble v-for="msg in messages" :key="msg.id || msg.ts" :msg="msg" />

        <!-- Thinking indicator -->
        <div v-if="isLoading" class="thinking-row">
          <div class="avatar">🤖</div>
          <div class="thinking-bubble">
            <span class="thinking-status">{{ statusText || 'Đang xử lý...' }}</span>
            <span class="dots"><span /><span /><span /></span>
          </div>
        </div>
      </div>
    </div>

    <!-- Input -->
    <ChatInput :is-loading="isLoading" @send="$emit('send', $event)" />
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import MessageBubble from './MessageBubble.vue'
import ChatInput from './ChatInput.vue'

const props = defineProps({
  messages: { type: Array, required: true },
  isLoading: { type: Boolean, default: false },
  statusText: { type: String, default: '' },
  title: { type: String, default: 'Cuộc trò chuyện' },
  wsReady: { type: Boolean, default: false },
})

defineEmits(['send'])

const scrollEl = ref(null)

const suggestions = [
  'Tin tức công nghệ AI mới nhất hôm nay?',
  'Tóm tắt tình hình thị trường chứng khoán VN',
  'Giải thích về Large Language Models',
]

function scrollToBottom() {
  nextTick(() => {
    if (scrollEl.value) {
      scrollEl.value.scrollTop = scrollEl.value.scrollHeight
    }
  })
}

watch(() => props.messages.length, scrollToBottom)
watch(() => props.isLoading, scrollToBottom)
watch(() => props.statusText, scrollToBottom)
</script>

<style scoped>
.chat-window {
  flex: 1;
  width: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
  background: #fff;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  border-bottom: 1px solid #e5e7eb;
  background: #fff;
  flex-shrink: 0;
}

.chat-title {
  font-weight: 600;
  font-size: 0.95rem;
  color: #111827;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 60%;
}

.ws-status {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 0.75rem;
  border-radius: 20px;
  padding: 3px 10px;
}

.ws-status.connected { background: #f0fdf4; color: #16a34a; }
.ws-status.disconnected { background: #fef3c7; color: #b45309; }

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}

.connected .dot { background: #22c55e; }
.disconnected .dot { background: #f59e0b; animation: pulse 1.2s infinite; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.messages-container {
  flex: 1;
  overflow-y: auto;
  padding: 20px 20px 10px;
}

.messages-inner {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

/* Empty state */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
  text-align: center;
  color: #6b7280;
}

.empty-icon { font-size: 3rem; margin-bottom: 16px; }
.empty-state h2 { font-size: 1.4rem; color: #111827; margin-bottom: 8px; }
.empty-state p { font-size: 0.9rem; margin-bottom: 24px; }

.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
  max-width: 560px;
}

.suggestion-chip {
  padding: 8px 14px;
  border: 1.5px solid #e5e7eb;
  border-radius: 20px;
  background: #fff;
  color: #374151;
  font-size: 0.83rem;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.suggestion-chip:hover {
  border-color: #6366f1;
  background: #f0f4ff;
  color: #4338ca;
}

/* Thinking indicator */
.thinking-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 6px 0;
  max-width: min(1100px, 100%);
  margin: 0 auto;
  width: 100%;
}

.avatar {
  width: 34px;
  height: 34px;
  min-width: 34px;
  border-radius: 50%;
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  margin-top: 2px;
}

.thinking-bubble {
  display: flex;
  align-items: center;
  gap: 10px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  border-top-left-radius: 4px;
  padding: 10px 14px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
  font-size: 0.85rem;
  color: #6b7280;
}

.thinking-status {
  font-style: italic;
}

/* Animated dots */
.dots {
  display: flex;
  gap: 4px;
  align-items: center;
}

.dots span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #9ca3af;
  animation: bounce 1.2s infinite;
}

.dots span:nth-child(2) { animation-delay: 0.2s; }
.dots span:nth-child(3) { animation-delay: 0.4s; }

@keyframes bounce {
  0%, 80%, 100% { transform: translateY(0); opacity: 0.6; }
  40% { transform: translateY(-5px); opacity: 1; }
}
</style>
