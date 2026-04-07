<template>
  <div class="personalization-container">
    <div class="section-header">
      <h3>Personalization</h3>
      <p class="section-desc">Customize your profile information</p>
    </div>

    <form class="personalization-form" @submit.prevent="handleSave">
      <!-- Nickname -->
      <div class="form-group">
        <label for="nickname" class="form-label">Bí danh</label>
        <input
          id="nickname"
          v-model="formData.nickname"
          type="text"
          class="form-input"
          placeholder="Nhập bí danh của bạn"
        />
      </div>

      <!-- Gender -->
      <div class="form-group">
        <label for="gender" class="form-label">Giới tính</label>
        <select id="gender" v-model="formData.gender" class="form-select">
          <option value="">Chọn giới tính</option>
          <option value="male">Nam</option>
          <option value="female">Nữ</option>
          <option value="other">Khác</option>
        </select>
      </div>

      <!-- Year of Birth -->
      <div class="form-group">
        <label for="yearOfBirth" class="form-label">Năm sinh</label>
        <input
          id="yearOfBirth"
          v-model="formData.yearOfBirth"
          type="number"
          class="form-input"
          placeholder="Nhập năm sinh"
          :min="1900"
          :max="new Date().getFullYear()"
        />
      </div>

      <!-- Hobbies -->
      <div class="form-group">
        <label for="hobbies" class="form-label">Sở thích</label>
        <textarea
          id="hobbies"
          v-model="formData.hobbies"
          class="form-textarea"
          placeholder="Nhập sở thích của bạn (cách nhau bằng dấu phẩy)"
          rows="3"
        />
      </div>

      <!-- Education Level -->
      <div class="form-group">
        <label for="educationLevel" class="form-label">Trình độ</label>
        <select id="educationLevel" v-model="formData.educationLevel" class="form-select">
          <option value="">Chọn trình độ</option>
          <option value="high_school">Trung học</option>
          <option value="bachelor">Cử nhân</option>
          <option value="master">Thạc sĩ</option>
          <option value="phd">Tiến sĩ</option>
          <option value="other">Khác</option>
        </select>
      </div>

      <!-- Save Button -->
      <div class="form-actions">
        <button type="submit" class="btn btn-primary" :disabled="isSaving">
          <span v-if="isSaving" class="spinner" />
          {{ isSaving ? 'Đang lưu...' : 'Lưu thay đổi' }}
        </button>
        <button type="button" class="btn btn-secondary" @click="resetForm">
          Hủy
        </button>
      </div>

      <!-- Success Message -->
      <div v-if="saveSuccess" class="success-message">
        ✓ Lưu thông tin thành công!
      </div>
    </form>
  </div>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from 'vue'

const props = defineProps({
  authUser: { type: Object, default: null },
})

const isSaving = ref(false)
const saveSuccess = ref(false)
const originalData = reactive({})

const formData = reactive({
  nickname: '',
  gender: '',
  yearOfBirth: '',
  hobbies: '',
  educationLevel: '',
})

onMounted(() => {
  loadPersonalizationData()
})

async function loadPersonalizationData() {
  try {
    if (!props.authUser?.email) return

    const response = await fetch(`/api/user/personalization`, {
      headers: {
        'X-User-Email': props.authUser.email,
      },
    })

    if (response.ok) {
      const data = await response.json()
      if (data) {
        Object.assign(formData, data)
        Object.assign(originalData, data)
      }
    }
  } catch (error) {
    console.error('Failed to load personalization data:', error)
  }
}

async function handleSave() {
  if (!props.authUser?.email) {
    alert('User not authenticated')
    return
  }

  isSaving.value = true
  saveSuccess.value = false

  try {
    const response = await fetch('/api/user/personalization', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-User-Email': props.authUser.email,
      },
      body: JSON.stringify(formData),
    })

    if (!response.ok) {
      throw new Error('Failed to save personalization data')
    }

    Object.assign(originalData, formData)
    saveSuccess.value = true

    // Hide success message after 3 seconds
    setTimeout(() => {
      saveSuccess.value = false
    }, 3000)
  } catch (error) {
    console.error('Error saving personalization:', error)
    alert('Lỗi khi lưu thông tin. Vui lòng thử lại.')
  } finally {
    isSaving.value = false
  }
}

function resetForm() {
  Object.assign(formData, originalData)
}
</script>

<style scoped>
.personalization-container {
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

.personalization-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #374151;
}

.form-input,
.form-select,
.form-textarea {
  padding: 10px 12px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  font-size: 0.875rem;
  font-family: inherit;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.form-input:focus,
.form-select:focus,
.form-textarea:focus {
  outline: none;
  border-color: #4f46e5;
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.1);
}

.form-textarea {
  resize: vertical;
  min-height: 100px;
}

.form-actions {
  display: flex;
  gap: 10px;
  padding-top: 12px;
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
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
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
