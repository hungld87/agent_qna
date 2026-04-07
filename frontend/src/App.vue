<template>
  <LoginScreen
    v-if="!isAuthenticated"
    :loading="authLoading"
    :error="authError"
    @credential="onGoogleCredential"
  />

  <template v-else>
    <SettingsModal
      :is-open="showSettings"
      :auth-user="authUser"
      @close="showSettings = false"
    />

    <div class="app">
      <Sidebar
        :conversations="conversations"
        :active-id="activeId"
        :user-id="userId"
        :auth-user="authUser"
        @new-chat="newChat"
        @select="selectConversation"
        @profile="onProfile"
        @settings="onSettings"
        @logout="onLogout"
      />
      <section class="main-pane">
        <header class="topbar">
          <div class="user-meta">
            <img v-if="authUser?.picture" :src="authUser.picture" alt="avatar" class="avatar" />
            <div>
              <p class="name">{{ authUser?.name || authUser?.email }}</p>
              <p class="email">{{ authUser?.email }}</p>
            </div>
          </div>
          <button class="logout-btn" @click="onLogout">Dang xuat</button>
        </header>

        <ChatWindow
          :messages="activeMessages"
          :is-loading="isLoading"
          :status-text="statusText"
          :title="activeTitle"
          :ws-ready="wsReady"
          @send="onSend"
        />
      </section>
    </div>
  </template>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import Sidebar from './components/Sidebar.vue'
import ChatWindow from './components/ChatWindow.vue'
import LoginScreen from './components/LoginScreen.vue'
import SettingsModal from './components/SettingsModal.vue'
import { useChat } from './composables/useChat.js'
import { useAuth } from './composables/useAuth.js'

const {
  user: authUser,
  loading: authLoading,
  error: authError,
  loginWithGoogleCredential,
  logout,
} = useAuth()

const isAuthenticated = computed(() => Boolean(authUser.value))
const showSettings = ref(false)

async function onGoogleCredential(credential) {
  try {
    await loginWithGoogleCredential(credential)
  } catch {
    // useAuth already sets error state for UI
  }
}

function onLogout() {
  logout()
}

function onProfile() {
  // TODO: Navigate to profile page or show profile modal
  console.log('Profile clicked')
}

function onSettings() {
  showSettings.value = true
}

// ── User identity ──────────────────────────────────────────
const userId = ref(
  localStorage.getItem('agent_user_id') || ''
)

watch(
  authUser,
  (value) => {
    const nextId = value?.google_sub || value?.email || ''
    if (!nextId) return
    userId.value = nextId
    localStorage.setItem('agent_user_id', nextId)
  },
  { immediate: true }
)

// ── Conversations ──────────────────────────────────────────
function loadConversations() {
  try {
    const stored = JSON.parse(localStorage.getItem('agent_conversations') || '[]')
    if (stored.length) return stored
  } catch {}
  return [{ id: crypto.randomUUID(), title: 'Cuộc trò chuyện 1', createdAt: Date.now() }]
}

const conversations = ref(loadConversations())
const activeId = ref(conversations.value[0].id)

watch(
  conversations,
  (val) => localStorage.setItem('agent_conversations', JSON.stringify(val)),
  { deep: true }
)

const activeTitle = computed(
  () => conversations.value.find((c) => c.id === activeId.value)?.title || 'Cuộc trò chuyện'
)

// ── Messages ────────────────────────────────────────────────
function loadMessages() {
  try {
    return JSON.parse(localStorage.getItem('agent_messages') || '{}')
  } catch {
    return {}
  }
}

const allMessages = ref(loadMessages())

watch(
  allMessages,
  (val) => localStorage.setItem('agent_messages', JSON.stringify(val)),
  { deep: true }
)

const activeMessages = computed(() => allMessages.value[activeId.value] || [])

function pushMessage(convId, msg) {
  if (!allMessages.value[convId]) allMessages.value[convId] = []
  allMessages.value[convId].push(msg)
}

// ── WebSocket chat ──────────────────────────────────────────
const { isLoading, statusText, wsReady, sendChat, sendDocument } = useChat(
  userId,
  activeId,
  (msg) => pushMessage(activeId.value, msg)
)

// ── UI actions ──────────────────────────────────────────────
function newChat() {
  const id = crypto.randomUUID()
  conversations.value.unshift({ id, title: 'Cuộc trò chuyện mới', createdAt: Date.now() })
  activeId.value = id
}

function selectConversation(id) {
  activeId.value = id
}

function onSend({ text, file, filename }) {
  if (!text && !file) return

  const msgText = text || `Xử lý file: ${filename}`

  // Push user message immediately
  pushMessage(activeId.value, {
    role: 'user',
    content: msgText,
    file: file ? { name: filename } : null,
    id: crypto.randomUUID(),
    ts: Date.now(),
  })

  // Update conversation title from the first message
  const conv = conversations.value.find((c) => c.id === activeId.value)
  if (conv && (conv.title === 'Cuộc trò chuyện mới' || conv.title === 'Cuộc trò chuyện 1')) {
    const label = file ? `📎 ${filename}` : text.slice(0, 45) + (text.length > 45 ? '…' : '')
    conv.title = label
  }

  if (file) {
    sendDocument(filename, file, msgText)
  } else {
    sendChat(text)
  }
}
</script>

<style>
.app {
  display: flex;
  height: 100vh;
  width: 100vw;
  overflow: hidden;
}

.main-pane {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  height: 70px;
  padding: 12px 18px;
  border-bottom: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #ffffff;
}

.user-meta {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  width: 38px;
  height: 38px;
  border-radius: 999px;
  object-fit: cover;
}

.name {
  color: #0f172a;
  font-weight: 600;
  line-height: 1.2;
}

.email {
  color: #64748b;
  font-size: 13px;
  line-height: 1.2;
}

.logout-btn {
  border: 1px solid #cbd5e1;
  background: #fff;
  color: #334155;
  border-radius: 999px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
}

.logout-btn:hover {
  background: #f8fafc;
}
</style>
