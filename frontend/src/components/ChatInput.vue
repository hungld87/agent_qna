<template>
  <div class="input-area">
    <!-- File preview badge -->
    <div v-if="pendingFile" class="file-chip">
      <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8"/>
      </svg>
      <span>{{ pendingFile.name }}</span>
      <button class="remove-file" @click="clearFile" title="Xoá file">×</button>
    </div>

    <div class="input-row">
      <!-- Attach button -->
      <label class="icon-btn" :class="{ disabled: isLoading }" title="Đính kèm file">
        <input
          ref="fileInput"
          type="file"
          hidden
          accept=".pdf,.md,.txt,.docx,.pptx"
          :disabled="isLoading"
          @change="onFileChange"
        />
        <svg width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/>
        </svg>
      </label>

      <!-- Textarea -->
      <textarea
        ref="textareaRef"
        v-model="text"
        :placeholder="isLoading ? 'Đang xử lý...' : 'Nhập câu hỏi... (Enter để gửi, Shift+Enter xuống dòng)'"
        :disabled="isLoading"
        rows="1"
        @keydown.enter.exact.prevent="submit"
        @input="autoResize"
      />

      <!-- Send button -->
      <button
        class="send-btn"
        :disabled="isLoading || (!text.trim() && !pendingFile)"
        @click="submit"
        title="Gửi"
      >
        <svg v-if="!isLoading" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
          <line x1="22" y1="2" x2="11" y2="13"/>
          <polygon points="22 2 15 22 11 13 2 9 22 2"/>
        </svg>
        <span v-else class="spinner" />
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick } from 'vue'

const props = defineProps({
  isLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['send'])

const text = ref('')
const pendingFile = ref(null)
const fileDataB64 = ref('')
const textareaRef = ref(null)
const fileInput = ref(null)

function autoResize() {
  const el = textareaRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 160) + 'px'
}

function onFileChange(e) {
  const file = e.target.files[0]
  if (!file) return
  pendingFile.value = file

  const reader = new FileReader()
  reader.onload = (ev) => {
    // Strip the data URI prefix, keep only the base64 payload
    fileDataB64.value = ev.target.result.split(',')[1] ?? ''
  }
  reader.readAsDataURL(file)

  // Reset file input so the same file can be re-selected
  if (fileInput.value) fileInput.value.value = ''
}

function clearFile() {
  pendingFile.value = null
  fileDataB64.value = ''
}

function submit() {
  const input = text.value.trim()
  const hasFile = !!pendingFile.value

  if (!input && !hasFile) return
  if (props.isLoading) return

  emit('send', {
    text: input || (hasFile ? `Xử lý file: ${pendingFile.value.name}` : ''),
    file: hasFile ? fileDataB64.value : null,
    filename: hasFile ? pendingFile.value.name : null,
  })

  text.value = ''
  clearFile()

  nextTick(() => {
    if (textareaRef.value) {
      textareaRef.value.style.height = 'auto'
    }
  })
}
</script>

<style scoped>
.input-area {
  padding: 10px 16px 14px;
  background: #fff;
  border-top: 1px solid #e5e7eb;
}

.file-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px 4px 8px;
  background: #eef2ff;
  border: 1px solid #c7d2fe;
  border-radius: 20px;
  font-size: 0.8rem;
  color: #4338ca;
  margin-bottom: 8px;
}

.remove-file {
  background: none;
  border: none;
  cursor: pointer;
  color: #6366f1;
  font-size: 1rem;
  line-height: 1;
  padding: 0 2px;
}

.input-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  background: #f9fafb;
  border: 1.5px solid #e5e7eb;
  border-radius: 12px;
  padding: 8px 10px;
  transition: border-color 0.15s;
}

.input-row:focus-within {
  border-color: #6366f1;
  background: #fff;
}

.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 7px;
  cursor: pointer;
  color: #6b7280;
  border: none;
  background: none;
  flex-shrink: 0;
  transition: background 0.12s, color 0.12s;
}

.icon-btn:hover:not(.disabled) { background: #e5e7eb; color: #374151; }
.icon-btn.disabled { opacity: 0.4; cursor: default; }

textarea {
  flex: 1;
  resize: none;
  border: none;
  background: none;
  outline: none;
  font-size: 0.9rem;
  line-height: 1.5;
  color: #111827;
  max-height: 160px;
  overflow-y: auto;
  font-family: inherit;
  padding: 2px 0;
}

textarea::placeholder { color: #9ca3af; }
textarea:disabled { opacity: 0.6; }

.send-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: none;
  background: #4f46e5;
  color: #fff;
  cursor: pointer;
  flex-shrink: 0;
  transition: background 0.15s, opacity 0.15s;
}

.send-btn:hover:not(:disabled) { background: #4338ca; }
.send-btn:disabled { opacity: 0.4; cursor: default; }

/* Spinner */
.spinner {
  display: inline-block;
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255,255,255,0.4);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }
</style>
