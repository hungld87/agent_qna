import { ref } from 'vue'

const STORAGE_KEY = 'agent_auth_user'

export function useAuth() {
  const user = ref(loadStoredUser())
  const loading = ref(false)
  const error = ref('')

  async function loginWithGoogleCredential(credential) {
    loading.value = true
    error.value = ''

    try {
      const res = await fetch('/auth/google', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ credential }),
      })

      const data = await res.json()
      if (!res.ok || !data.ok) {
        throw new Error(data.detail || 'Google login failed')
      }

      user.value = data.user
      localStorage.setItem(STORAGE_KEY, JSON.stringify(data.user))
      return data.user
    } catch (err) {
      error.value = err?.message || 'Login failed'
      throw err
    } finally {
      loading.value = false
    }
  }

  function logout() {
    user.value = null
    localStorage.removeItem(STORAGE_KEY)
  }

  return {
    user,
    loading,
    error,
    loginWithGoogleCredential,
    logout,
  }
}

function loadStoredUser() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}
