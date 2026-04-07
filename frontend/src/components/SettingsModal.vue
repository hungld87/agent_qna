<template>
  <div v-if="isOpen" class="modal-overlay" @click.self="closeModal">
    <div class="modal-container">
      <div class="modal-header">
        <h2>Settings</h2>
        <button class="close-btn" @click="closeModal">
          <svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path d="M18 6L6 18M6 6l12 12"/>
          </svg>
        </button>
      </div>

      <div class="modal-content">
        <!-- Left Menu -->
        <aside class="settings-menu">
          <button
            v-for="item in menuItems"
            :key="item.id"
            class="menu-item"
            :class="{ active: activeTab === item.id }"
            @click="activeTab = item.id"
          >
            <svg v-if="item.id === 'personalization'" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 3.6-7 8-7s8 3 8 7"/>
            </svg>
            <svg v-else width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path d="M12 6.253v13m0-13C6.5 9.253 2 13.97 2 19.5S6.5 29.747 12 32.753m0-26.5c5.5 3.006 10 7.723 10 13.253S17.5 29.747 12 32.753"/>
            </svg>
            {{ item.label }}
          </button>
        </aside>

        <!-- Right Content -->
        <main class="settings-content">
          <Personalization v-if="activeTab === 'personalization'" :auth-user="authUser" />
          <Knowledge v-if="activeTab === 'knowledge'" :auth-user="authUser" />
        </main>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import Personalization from './settings/Personalization.vue'
import Knowledge from './settings/Knowledge.vue'

defineProps({
  isOpen: { type: Boolean, default: false },
  authUser: { type: Object, default: null },
})

const emit = defineEmits(['close'])

const activeTab = ref('personalization')

const menuItems = [
  {
    id: 'personalization',
    label: 'Personalization',
  },
  {
    id: 'knowledge',
    label: 'Knowledge',
  }
]

function closeModal() {
  emit('close')
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
  animation: fadeIn 0.2s ease-out;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
  width: 90%;
  max-width: 900px;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
  animation: slideUp 0.3s ease-out;
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.modal-header {
  padding: 20px 24px;
  border-bottom: 1px solid #e5e7eb;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.modal-header h2 {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
  color: #111827;
}

.close-btn {
  width: 32px;
  height: 32px;
  border: none;
  border-radius: 6px;
  background: none;
  color: #6b7280;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.2s, color 0.2s;
}

.close-btn:hover {
  background: #f3f4f6;
  color: #111827;
}

.modal-content {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.settings-menu {
  width: 200px;
  border-right: 1px solid #e5e7eb;
  padding: 12px 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  background: #fafafa;
  overflow-y: auto;
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border: none;
  border-radius: 6px;
  background: none;
  color: #4b5563;
  font-size: 0.9rem;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
  text-align: left;
}

.menu-item:hover {
  background: #e5e7eb;
}

.menu-item.active {
  background: white;
  color: #4f46e5;
  font-weight: 600;
  box-shadow: inset 0 0 0 1px #e0e7ff;
}

.settings-content {
  flex: 1;
  padding: 24px;
  overflow-y: auto;
}

:global(.picker-dialog),
:global(.picker-dialog-bg),
:global(.picker),
:global(.picker iframe) {
  z-index: 20000 !important;
}
</style>
