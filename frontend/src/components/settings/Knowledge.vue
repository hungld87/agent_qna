<template>
  <div class="knowledge-container">
    <div class="section-header">
      <h3>Knowledge</h3>
      <p class="section-desc">Manage your knowledge sources from Google Drive</p>
    </div>

    <!-- Selected Folders List -->
    <div v-if="selectedFolders.length > 0" class="selected-folders">
      <h4 class="folders-title">Selected Folders</h4>
      <div class="folder-list">
        <div v-for="folder in selectedFolders" :key="folder.id" class="folder-item">
          <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"/>
          </svg>
          <div class="folder-info">
            <p class="folder-name">{{ folder.name }}</p>
            <p class="folder-id">{{ folder.id }}</p>
          </div>
          <button class="remove-btn" @click="removeFolder(folder.id)" title="Remove folder">
            <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path d="M6 18L18 6M6 6l12 12"/>
            </svg>
          </button>
        </div>
      </div>
    </div>

    <!-- Empty State -->
    <div v-else class="empty-state">
      <svg width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
        <path d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"/>
      </svg>
      <p class="empty-text">No folders selected yet</p>
      <p class="empty-subtext">Choose a folder from Google Drive to add knowledge sources</p>
    </div>

    <!-- Action Buttons -->
    <div class="action-buttons">
      <button class="btn btn-primary" @click="openGooglePicker" :disabled="isLoadingPicker || !isPickerReady">
        <svg v-if="!isLoadingPicker" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path d="M12 5v14M5 12h14"/>
        </svg>
        <span v-if="isLoadingPicker" class="spinner" />
        {{ isLoadingPicker ? 'Loading...' : 'Select Google Drive Folder' }}
      </button>

      <button
        v-if="selectedFolders.length > 0"
        class="btn btn-secondary"
        @click="handleSync"
        :disabled="isSyncing"
      >
        <span v-if="isSyncing" class="spinner" />
        {{ isSyncing ? 'Syncing...' : 'Sync Knowledge' }}
      </button>
    </div>

    <!-- Status Messages -->
    <div v-if="syncSuccess" class="success-message">
      ✓ Knowledge base synced successfully!
    </div>
    <div v-if="isSyncing" class="progress-card">
      <div class="progress-top">
        <span class="progress-stage">{{ syncStage }}</span>
        <span class="progress-percent">{{ syncProgress }}%</span>
      </div>
      <div class="progress-bar">
        <div class="progress-fill" :style="{ width: `${syncProgress}%` }" />
      </div>
      <p class="progress-message">{{ syncMessage }}</p>
      <p v-if="totalFiles > 0" class="progress-files">{{ processedFiles }}/{{ totalFiles }} files processed</p>
    </div>
    <div v-else-if="!isPickerReady" class="info-message">
      Dang khoi tao Google Drive Picker...
    </div>
    <div v-if="errorMessage" class="error-message">
      ✗ {{ errorMessage }}
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || ''
const GOOGLE_PROJECT_ID = import.meta.env.VITE_GOOGLE_PROJECT_ID || ''
const GOOGLE_API_KEY = import.meta.env.VITE_GOOGLE_API_KEY || ''
const DRIVE_SCOPE = import.meta.env.VITE_GOOGLE_DRIVE_SCOPE || 'https://www.googleapis.com/auth/drive.file'

let pickerApiPromise = null
let gisReadyPromise = null
let tokenClient = null

const props = defineProps({
  authUser: { type: Object, default: null },
})

const selectedFolders = ref([])
const isLoadingPicker = ref(false)
const isPickerReady = ref(false)
const isSyncing = ref(false)
const syncSuccess = ref(false)
const errorMessage = ref('')
const driveAccessToken = ref('')
const syncProgress = ref(0)
const syncStage = ref('idle')
const syncMessage = ref('')
const processedFiles = ref(0)
const totalFiles = ref(0)

let progressTimer = null

onMounted(() => {
  loadSelectedFolders()
  initializeGooglePicker()
})

onUnmounted(() => {
  stopProgressPolling()
})

async function loadSelectedFolders() {
  try {
    if (!props.authUser?.email) return

    const response = await fetch(`/api/user/knowledge`, {
      headers: {
        'X-User-Email': props.authUser.email,
      },
    })

    if (response.ok) {
      const data = await response.json()
      if (data.folders) {
        selectedFolders.value = data.folders
      }
    }
  } catch (error) {
    console.error('Failed to load selected folders:', error)
  }
}

async function initializeGooglePicker() {
  errorMessage.value = ''

  if (!GOOGLE_CLIENT_ID) {
    errorMessage.value = 'Thieu VITE_GOOGLE_CLIENT_ID trong frontend/.env.'
    return
  }

  try {
    await Promise.all([loadPickerApi(), waitForGoogleIdentitySdk()])
    isPickerReady.value = true
  } catch (error) {
    console.error('Failed to initialize Google Picker:', error)
    errorMessage.value = 'Khong tai duoc Google Picker. Kiem tra mang va cau hinh Google Cloud, sau do thu lai.'
  }
}

function loadPickerApi() {
  if (window.gapi?.picker) {
    return Promise.resolve()
  }

  if (pickerApiPromise) {
    return pickerApiPromise
  }

  pickerApiPromise = new Promise((resolve, reject) => {
    const existingScript = document.querySelector('script[data-google-picker-api="true"]')
    if (existingScript) {
      existingScript.addEventListener('load', () => {
        window.gapi.load('picker', { callback: resolve, onerror: reject })
      }, { once: true })
      existingScript.addEventListener('error', reject, { once: true })
      return
    }

    const script = document.createElement('script')
    script.src = 'https://apis.google.com/js/api.js'
    script.async = true
    script.defer = true
    script.dataset.googlePickerApi = 'true'
    script.onload = () => {
      window.gapi.load('picker', { callback: resolve, onerror: reject })
    }
    script.onerror = () => reject(new Error('Failed to load Google API script'))
    document.head.appendChild(script)
  })

  return pickerApiPromise
}

function waitForGoogleIdentitySdk() {
  if (window.google?.accounts?.oauth2) {
    return Promise.resolve()
  }

  if (gisReadyPromise) {
    return gisReadyPromise
  }

  gisReadyPromise = new Promise((resolve, reject) => {
    let attempts = 0
    const maxAttempts = 40
    const timer = setInterval(() => {
      attempts += 1
      if (window.google?.accounts?.oauth2) {
        clearInterval(timer)
        resolve()
        return
      }

      if (attempts >= maxAttempts) {
        clearInterval(timer)
        reject(new Error('Google Identity Services SDK not ready'))
      }
    }, 250)
  })

  return gisReadyPromise
}

function requestDriveAccessToken() {
  return new Promise((resolve, reject) => {
    if (!window.google?.accounts?.oauth2) {
      reject(new Error('Google Identity Services SDK not ready'))
      return
    }

    if (!tokenClient) {
      tokenClient = window.google.accounts.oauth2.initTokenClient({
        client_id: GOOGLE_CLIENT_ID,
        scope: DRIVE_SCOPE,
        callback: (response) => {
          if (response?.error) {
            reject(new Error(response.error))
            return
          }

          if (!response?.access_token) {
            reject(new Error('Google Drive access token was not returned'))
            return
          }

          driveAccessToken.value = response.access_token
          resolve(response.access_token)
        },
      })
    } else {
      tokenClient.callback = (response) => {
        if (response?.error) {
          reject(new Error(response.error))
          return
        }

        if (!response?.access_token) {
          reject(new Error('Google Drive access token was not returned'))
          return
        }

        driveAccessToken.value = response.access_token
        resolve(response.access_token)
      }
    }

    tokenClient.requestAccessToken({ prompt: driveAccessToken.value ? '' : 'consent' })
  })
}

async function openGooglePicker() {
  isLoadingPicker.value = true
  errorMessage.value = ''

  try {
    await initializeGooglePicker()

    if (!window.gapi?.picker) {
      throw new Error('Google Picker API is not available')
    }

    const accessToken = await requestDriveAccessToken()
    const view = new window.google.picker.DocsView(window.google.picker.ViewId.FOLDERS)
      .setIncludeFolders(true)
      .setSelectFolderEnabled(true)

    const builder = new window.google.picker.PickerBuilder()
      .enableFeature(window.google.picker.Feature.MULTISELECT_ENABLED)
      .setOAuthToken(accessToken)
      .setOrigin(window.location.origin)
      .addView(view)
      .setCallback(handlePickerResult)

    if (GOOGLE_PROJECT_ID) {
      builder.setAppId(GOOGLE_PROJECT_ID)
    }

    if (GOOGLE_API_KEY) {
      builder.setDeveloperKey(GOOGLE_API_KEY)
    }

    const picker = builder.build()
    picker.setVisible(true)
  } catch (error) {
    console.error('Failed to open Google Picker:', error)
    if (!GOOGLE_API_KEY) {
      errorMessage.value = 'Thieu VITE_GOOGLE_API_KEY trong frontend/.env de mo Google Drive Picker.'
    } else {
      errorMessage.value = error?.message || 'Khong mo duoc Google Drive Picker.'
    }
  } finally {
    isLoadingPicker.value = false
  }
}

function handlePickerResult(data) {
  if (data.action === window.google?.picker?.Action?.PICKED) {
    const docs = data.docs

    docs.forEach((doc) => {
      const exists = selectedFolders.value.some((f) => f.id === doc.id)
      const docId = doc.id || doc[window.google.picker.Document.ID]
      const docName = doc.name || doc[window.google.picker.Document.NAME]
      const mimeType = doc.mimeType || doc[window.google.picker.Document.MIME_TYPE]

      if (!exists && mimeType === 'application/vnd.google-apps.folder') {
        selectedFolders.value.push({
          id: docId,
          name: docName,
          mimeType,
        })
      }
    })

    saveFolders()
  }
}

function removeFolder(folderId) {
  selectedFolders.value = selectedFolders.value.filter((f) => f.id !== folderId)
  saveFolders()
}

async function saveFolders() {
  try {
    if (!props.authUser?.email) return

    const response = await fetch('/api/user/knowledge', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-User-Email': props.authUser.email,
      },
      body: JSON.stringify({ folders: selectedFolders.value }),
    })

    if (!response.ok) {
      throw new Error('Failed to save folders')
    }

    errorMessage.value = ''
  } catch (error) {
    console.error('Error saving folders:', error)
    errorMessage.value = 'Failed to save folder selections'
  }
}

async function handleSync() {
  if (selectedFolders.value.length === 0) {
    errorMessage.value = 'Please select at least one folder first'
    return
  }

  isSyncing.value = true
  syncSuccess.value = false
  errorMessage.value = ''
  syncProgress.value = 0
  syncStage.value = 'preparing'
  syncMessage.value = 'Starting sync...'
  processedFiles.value = 0
  totalFiles.value = 0

  try {
    if (!props.authUser?.email) throw new Error('User not authenticated')

    if (!driveAccessToken.value) {
      await requestDriveAccessToken()
    }

    if (!driveAccessToken.value) {
      throw new Error('Unable to get Google Drive access token. Please try again.')
    }

    const response = await fetch('/api/user/knowledge/sync', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-User-Email': props.authUser.email,
      },
      body: JSON.stringify({ 
        folders: selectedFolders.value,
        access_token: driveAccessToken.value 
      }),
    })

    if (!response.ok) {
      const error = await response.json()
      throw new Error(error.detail || error.message || 'Sync failed')
    }

    await response.json()
    startProgressPolling()
  } catch (error) {
    console.error('Error syncing knowledge:', error)
    errorMessage.value = error.message || 'Failed to sync knowledge base'
    isSyncing.value = false
  } finally {
    // Progress polling will set isSyncing=false when job completes/errors.
  }
}

function stopProgressPolling() {
  if (progressTimer) {
    clearInterval(progressTimer)
    progressTimer = null
  }
}

function startProgressPolling() {
  stopProgressPolling()

  const poll = async () => {
    try {
      const response = await fetch('/api/user/knowledge/sync/status', {
        headers: {
          'X-User-Email': props.authUser.email,
        },
      })

      if (!response.ok) {
        throw new Error('Failed to fetch sync status')
      }

      const data = await response.json()
      syncProgress.value = data.progress || 0
      syncStage.value = data.stage || 'idle'
      syncMessage.value = data.message || ''
      processedFiles.value = data.processed_files || 0
      totalFiles.value = data.total_files || 0

      if (data.status === 'completed') {
        syncSuccess.value = true
        isSyncing.value = false
        stopProgressPolling()
        setTimeout(() => {
          syncSuccess.value = false
        }, 5000)
      } else if (data.status === 'error') {
        isSyncing.value = false
        if ((data.message || '').includes('No files were downloaded from Google Drive')) {
          errorMessage.value = `${data.message} Thu lai bang cach mo lai Google Picker va cap quyen lai.`
        } else {
          errorMessage.value = data.message || 'Sync failed'
        }
        stopProgressPolling()
      } else if (!data.is_running && data.status !== 'running' && data.status !== 'downloading') {
        isSyncing.value = false
        stopProgressPolling()
      }
    } catch (error) {
      console.error('Error polling sync status:', error)
      errorMessage.value = 'Unable to fetch sync progress'
      isSyncing.value = false
      stopProgressPolling()
    }
  }

  poll()
  progressTimer = setInterval(poll, 1000)
}
</script>

<style scoped>
.knowledge-container {
  max-width: 600px;
}

.section-header {
  margin-bottom: 24px;
}

.section-header h3 {
  margin: 0 0 8px;
  font-size: 1.25rem;
  font-weight: 700;
  color: #111827;
}

.section-desc {
  margin: 0;
  font-size: 0.875rem;
  color: #6b7280;
}

.selected-folders {
  margin-bottom: 24px;
}

.folders-title {
  margin: 0 0 12px;
  font-size: 0.925rem;
  font-weight: 600;
  color: #374151;
}

.folder-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.folder-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: #f9fafb;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  transition: all 0.2s;
}

.folder-item:hover {
  background: #f3f4f6;
  border-color: #d1d5db;
}

.folder-item svg {
  flex-shrink: 0;
  color: #6366f1;
}

.folder-info {
  flex: 1;
  min-width: 0;
}

.folder-name {
  margin: 0 0 2px;
  font-size: 0.875rem;
  font-weight: 600;
  color: #111827;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.folder-id {
  margin: 0;
  font-size: 0.75rem;
  color: #9ca3af;
  font-family: 'Courier New', monospace;
}

.remove-btn {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 4px;
  background: none;
  color: #ef4444;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.remove-btn:hover {
  background: #fee2e2;
}

.empty-state {
  text-align: center;
  padding: 48px 24px;
  background: #f9fafb;
  border: 2px dashed #e5e7eb;
  border-radius: 8px;
  color: #6b7280;
  margin-bottom: 24px;
}

.empty-state svg {
  margin-bottom: 16px;
  opacity: 0.5;
}

.empty-text {
  margin: 0 0 4px;
  font-size: 0.925rem;
  font-weight: 600;
  color: #374151;
}

.empty-subtext {
  margin: 0;
  font-size: 0.75rem;
}

.progress-card {
  margin-top: 12px;
  padding: 12px;
  border: 1px solid #dbeafe;
  border-radius: 8px;
  background: #eff6ff;
}

.progress-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.progress-stage {
  font-size: 0.8125rem;
  font-weight: 600;
  color: #1e3a8a;
  text-transform: capitalize;
}

.progress-percent {
  font-size: 0.8125rem;
  font-weight: 700;
  color: #1d4ed8;
}

.progress-bar {
  width: 100%;
  height: 8px;
  border-radius: 999px;
  background: #dbeafe;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #3b82f6, #2563eb);
  transition: width 0.3s ease;
}

.progress-message {
  margin: 8px 0 0;
  font-size: 0.8125rem;
  color: #1f2937;
}

.progress-files {
  margin: 4px 0 0;
  font-size: 0.75rem;
  color: #374151;
}

.action-buttons {
  display: flex;
  gap: 10px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.btn {
  padding: 10px 20px;
  border: none;
  border-radius: 6px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  gap: 8px;
}

.btn-primary {
  background: #4f46e5;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #4338ca;
}

.btn-primary:disabled {
  background: #a5a5ff;
  cursor: not-allowed;
}

.btn-secondary {
  background: #f3f4f6;
  color: #374151;
}

.btn-secondary:hover {
  background: #e5e7eb;
}

.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.success-message {
  padding: 12px 16px;
  background: #dcfce7;
  border: 1px solid #86efac;
  border-radius: 6px;
  color: #166534;
  font-size: 0.875rem;
  font-weight: 500;
  margin-bottom: 12px;
  animation: slideUp 0.3s ease-out;
}

.info-message {
  padding: 12px 16px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 6px;
  color: #1d4ed8;
  font-size: 0.875rem;
  font-weight: 500;
  margin-bottom: 12px;
}

.error-message {
  padding: 12px 16px;
  background: #fee2e2;
  border: 1px solid #fca5a5;
  border-radius: 6px;
  color: #991b1b;
  font-size: 0.875rem;
  font-weight: 500;
  margin-bottom: 12px;
  animation: slideUp 0.3s ease-out;
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
