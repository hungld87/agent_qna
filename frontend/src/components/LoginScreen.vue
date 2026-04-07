<template>
  <section class="login-shell">
    <div class="login-card">
      <p class="eyebrow">AI Agent Workspace</p>
      <h1>Dang nhap de tiep tuc</h1>
      <p class="subtitle">
        Su dung tai khoan Google de xac thuc. Sau khi dang nhap thanh cong,
        thong tin user se duoc luu vao bang ai_agent trong PostgreSQL.
      </p>

      <div id="google-signin-button" class="google-slot"></div>

      <p v-if="setupError" class="error">{{ setupError }}</p>
      <p v-if="loading" class="status">Dang xac thuc voi Google...</p>
      <p v-if="error" class="error">{{ error }}</p>
    </div>
  </section>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

const props = defineProps({
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['credential'])
const setupError = ref('')
let sdkTimer = null

function isGoogleSdkReady() {
  return Boolean(window.google && window.google.accounts && window.google.accounts.id)
}

function renderGoogleButton(clientId) {
  window.google.accounts.id.initialize({
    client_id: clientId,
    callback: (response) => {
      if (response?.credential) {
        emit('credential', response.credential)
      }
    },
  })

  window.google.accounts.id.renderButton(
    document.getElementById('google-signin-button'),
    {
      theme: 'outline',
      size: 'large',
      width: 320,
      text: 'signin_with',
      shape: 'pill',
    }
  )
}

function waitForGoogleSdk(clientId) {
  let attempts = 0
  const maxAttempts = 40

  const tick = () => {
    attempts += 1
    if (isGoogleSdkReady()) {
      setupError.value = ''
      clearInterval(sdkTimer)
      sdkTimer = null
      renderGoogleButton(clientId)
      return
    }

    if (attempts >= maxAttempts) {
      clearInterval(sdkTimer)
      sdkTimer = null
      setupError.value = 'Google Identity SDK chua tai duoc. Kiem tra mang, ad-block hoac CSP, sau do thu tai lai trang.'
    }
  }

  tick()
  if (!sdkTimer) {
    sdkTimer = setInterval(tick, 250)
  }
}

onMounted(() => {
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID
  if (!clientId) {
    setupError.value = 'Thieu VITE_GOOGLE_CLIENT_ID trong frontend/.env. Google button khong the hien thi.'
    return
  }

  waitForGoogleSdk(clientId)
})

onUnmounted(() => {
  if (sdkTimer) {
    clearInterval(sdkTimer)
    sdkTimer = null
  }
})
</script>

<style scoped>
.login-shell {
  min-height: 100vh;
  width: 100%;
  display: grid;
  place-items: center;
  padding: 24px;
  background: radial-gradient(circle at 15% 20%, #fef3c7 0%, #fff7ed 28%, #eff6ff 65%, #ffffff 100%);
}

.login-card {
  width: min(560px, 100%);
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid #e2e8f0;
  border-radius: 18px;
  padding: 36px;
  box-shadow: 0 22px 70px rgba(15, 23, 42, 0.13);
}

.eyebrow {
  font-size: 12px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #475569;
  margin-bottom: 10px;
}

h1 {
  font-size: 34px;
  line-height: 1.1;
  color: #0f172a;
  margin-bottom: 14px;
}

.subtitle {
  font-size: 15px;
  color: #334155;
  line-height: 1.6;
  margin-bottom: 24px;
}

.google-slot {
  min-height: 44px;
}

.status {
  margin-top: 14px;
  color: #475569;
  font-size: 14px;
}

.error {
  margin-top: 14px;
  color: #b91c1c;
  font-size: 14px;
}
</style>
