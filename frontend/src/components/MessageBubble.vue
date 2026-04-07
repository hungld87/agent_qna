<template>
  <div class="bubble-row" :class="msg.role">
    <!-- AI avatar -->
    <div v-if="msg.role === 'assistant'" class="avatar">
      <span v-if="!msg.isError">🤖</span>
      <span v-else>⚠️</span>
    </div>

    <div class="bubble" :class="{ error: msg.isError }">
      <!-- File attachment badge -->
      <div v-if="msg.file" class="file-badge">
        <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
          <polyline points="14 2 14 8 20 8"/>
        </svg>
        {{ msg.file.name }}
      </div>

      <!-- Message content (markdown for assistant, plain for user) -->
      <div
        v-if="msg.role === 'assistant'"
        class="md-content"
        v-html="rendered"
      />
      <div v-else class="plain-text">{{ msg.content }}</div>

      <!-- Document meta info -->
      <div v-if="msg.meta" class="meta-bar">
        <span>📄 {{ msg.meta.filename }}</span>
        <span class="meta-sep">·</span>
        <span>{{ msg.meta.detected_task }}</span>
        <span class="meta-sep">·</span>
        <span>{{ msg.meta.chunks }} phần</span>
      </div>
    </div>

    <!-- User avatar -->
    <div v-if="msg.role === 'user'" class="avatar user-avatar">👤</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { marked } from 'marked'

const props = defineProps({
  msg: { type: Object, required: true },
})

// Configure marked
marked.setOptions({ breaks: true, gfm: true })

const rendered = computed(() => {
  if (props.msg.role !== 'assistant' || !props.msg.content) return ''
  return marked.parse(props.msg.content)
})
</script>

<style scoped>
.bubble-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 6px 0;
  max-width: min(1100px, 100%);
  margin: 0 auto;
  width: 100%;
}

.bubble-row.user {
  flex-direction: row-reverse;
}

.avatar {
  width: 34px;
  height: 34px;
  min-width: 34px;
  border-radius: 50%;
  background: #f3f4f6;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  border: 1px solid #e5e7eb;
  margin-top: 2px;
}

.user-avatar {
  background: #ede9fe;
  border-color: #c4b5fd;
}

.bubble {
  max-width: min(860px, calc(100% - 50px));
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 0.9rem;
  line-height: 1.55;
  word-break: break-word;
}

@media (max-width: 900px) {
  .bubble-row {
    max-width: 100%;
  }

  .bubble {
    max-width: calc(100% - 50px);
  }
}

/* AI bubble */
.bubble-row.assistant .bubble {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-top-left-radius: 4px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}

/* User bubble */
.bubble-row.user .bubble {
  background: #4f46e5;
  color: #fff;
  border-top-right-radius: 4px;
  border: none;
}

/* Error bubble */
.bubble.error {
  background: #fff5f5;
  border-color: #fca5a5;
  color: #b91c1c;
}

.plain-text {
  white-space: pre-wrap;
}

.file-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  background: rgba(255,255,255,0.15);
  border-radius: 5px;
  font-size: 0.78rem;
  margin-bottom: 6px;
  border: 1px solid rgba(255,255,255,0.3);
}

.bubble-row.assistant .file-badge {
  background: #f0f4ff;
  border-color: #c7d2fe;
  color: #4338ca;
}

.meta-bar {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  color: #9ca3af;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid #f3f4f6;
}

.meta-sep { color: #d1d5db; }
</style>
