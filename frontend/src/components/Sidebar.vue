<template>
  <aside class="sidebar">
    <!-- Logo -->
    <div class="sidebar-header">
      <span class="logo">🤖 AI Agent</span>
    </div>

    <!-- New chat -->
    <button class="new-chat-btn" @click="$emit('new-chat')">
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <path d="M12 5v14M5 12h14" stroke-linecap="round"/>
      </svg>
      Cuộc trò chuyện mới
    </button>

    <!-- Conversation list -->
    <div class="conv-list">
      <button
        v-for="conv in conversations"
        :key="conv.id"
        class="conv-item"
        :class="{ active: conv.id === activeId }"
        @click="$emit('select', conv.id)"
      >
        <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
        </svg>
        <span class="conv-title">{{ conv.title }}</span>
      </button>
    </div>

    <!-- User info -->
    <div class="sidebar-footer">
      <div class="user-chip" @click="userMenuOpen = !userMenuOpen">
        <img v-if="authUser?.picture" :src="authUser.picture" alt="avatar" class="user-avatar" />
        <div class="user-info">
          <p class="user-name">{{ authUser?.name || 'User' }}</p>
          <p class="user-plan">Free</p>
        </div>
        <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" :class="{ 'menu-open': userMenuOpen }">
          <path d="M19 14l-7 7m0 0l-7-7m7 7V3"/>
        </svg>

        <!-- User menu dropdown -->
        <div v-if="userMenuOpen" class="user-menu-dropdown">
          <button class="menu-item" @click="handleProfile">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 3.6-7 8-7s8 3 8 7"/>
            </svg>
            Profile
          </button>
          <button class="menu-item" @click="handleSettings">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="1"/><path d="M12 1v6m0 6v6M4.22 4.22l4.24 4.24m2.24 2.24l4.24 4.24M1 12h6m6 0h6m3.22-7.22l-4.24 4.24m-2.24 2.24l-4.24 4.24"/>
            </svg>
            Settings
          </button>
          <button class="menu-item logout" @click="handleLogout">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/>
            </svg>
            Log out
          </button>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  conversations: { type: Array, required: true },
  activeId: { type: String, required: true },
  userId: { type: String, required: true },
  authUser: { type: Object, default: null },
})

const emit = defineEmits(['new-chat', 'select', 'profile', 'settings', 'logout'])

const userMenuOpen = ref(false)

function handleProfile() {
  userMenuOpen.value = false
  emit('profile')
}

function handleSettings() {
  userMenuOpen.value = false
  emit('settings')
}

function handleLogout() {
  userMenuOpen.value = false
  emit('logout')
}
</script>

<style scoped>
.sidebar {
  width: 260px;
  min-width: 260px;
  background: #f9fafb;
  border-right: 1px solid #e5e7eb;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}

.sidebar-header {
  padding: 18px 16px 12px;
  border-bottom: 1px solid #e5e7eb;
}

.logo {
  font-size: 1.05rem;
  font-weight: 700;
  color: #111827;
  letter-spacing: -0.02em;
}

.new-chat-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 10px 6px;
  padding: 9px 14px;
  border: 1.5px dashed #d1d5db;
  border-radius: 8px;
  background: none;
  color: #374151;
  font-size: 0.875rem;
  cursor: pointer;
  width: calc(100% - 20px);
  transition: background 0.15s, border-color 0.15s;
}

.new-chat-btn:hover {
  background: #f0f4ff;
  border-color: #6366f1;
  color: #4f46e5;
}

.conv-list {
  flex: 1;
  overflow-y: auto;
  padding: 4px 8px;
}

.conv-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 7px;
  background: none;
  color: #374151;
  font-size: 0.85rem;
  cursor: pointer;
  text-align: left;
  transition: background 0.12s;
  white-space: nowrap;
  overflow: hidden;
}

.conv-item:hover { background: #e5e7eb; }
.conv-item.active { background: #e0e7ff; color: #3730a3; font-weight: 500; }

.conv-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.sidebar-footer {
  padding: 12px 14px;
  border-top: 1px solid #e5e7eb;
  position: relative;
}

.user-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  background: #f3f4f6;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
  position: relative;
}

.user-chip:hover {
  background: #e5e7eb;
  border-color: #d1d5db;
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  object-fit: cover;
}

.user-info {
  flex: 1;
  min-width: 0;
}

.user-name {
  margin: 0;
  font-size: 0.85rem;
  font-weight: 600;
  color: #111827;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-plan {
  margin: 0;
  font-size: 0.75rem;
  color: #6b7280;
}

.user-chip svg {
  width: 16px;
  height: 16px;
  color: #9ca3af;
  transition: transform 0.2s;
  flex-shrink: 0;
}

.user-chip svg.menu-open {
  transform: scaleY(-1);
}

.user-menu-dropdown {
  position: absolute;
  bottom: 100%;
  left: 0;
  right: 0;
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  margin-bottom: 8px;
  overflow: hidden;
  z-index: 1000;
  animation: slideUp 0.15s ease-out;
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 14px;
  border: none;
  background: none;
  color: #374151;
  font-size: 0.875rem;
  text-align: left;
  cursor: pointer;
  transition: background 0.12s;
}

.menu-item:hover {
  background: #f3f4f6;
}

.menu-item.logout {
  border-top: 1px solid #e5e7eb;
  color: #dc2626;
}

.menu-item.logout:hover {
  background: #fee2e2;
}

.menu-item svg {
  color: inherit;
  flex-shrink: 0;
}
</style>
