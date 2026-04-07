import { ref, watch, onUnmounted } from 'vue'

/**
 * Manages a WebSocket connection for a given user + conversation.
 * @param {import('vue').Ref<string>} userId
 * @param {import('vue').Ref<string>} conversationId
 * @param {(msg: object) => void} onMessage  — called for each completed assistant message
 */
export function useChat(userId, conversationId, onMessage) {
  const isLoading = ref(false)
  const statusText = ref('')
  const wsReady = ref(false)

  let ws = null
  let reconnectTimer = null
  let shouldReconnect = true
  let pendingMessages = []

  function getUrl() {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const uid = typeof userId === 'object' ? userId.value : userId
    const cid = typeof conversationId === 'object' ? conversationId.value : conversationId
    return `${proto}//${window.location.host}/ws/${uid}/${cid}`
  }

  function connect() {
    clearTimeout(reconnectTimer)
    const uid = typeof userId === 'object' ? userId.value : userId
    const cid = typeof conversationId === 'object' ? conversationId.value : conversationId
    if (!uid || !cid) {
      wsReady.value = false
      return
    }
    if (ws) {
      ws.onclose = null
      ws.close()
    }
    ws = new WebSocket(getUrl())
    wsReady.value = false

    ws.onopen = () => {
      wsReady.value = true
      flushPendingMessages()
    }

    ws.onmessage = (event) => {
      let msg
      try { msg = JSON.parse(event.data) } catch { return }

      if (msg.type === 'status') {
        statusText.value = msg.content
      } else if (msg.type === 'done') {
        isLoading.value = false
        statusText.value = ''
        onMessage({
          role: 'assistant',
          content: msg.content,
          meta: msg.meta || null,
          id: Date.now().toString(),
          ts: Date.now(),
        })
      } else if (msg.type === 'error') {
        isLoading.value = false
        statusText.value = ''
        onMessage({
          role: 'assistant',
          content: msg.content,
          isError: true,
          id: Date.now().toString(),
          ts: Date.now(),
        })
      }
    }

    ws.onclose = () => {
      wsReady.value = false
      if (shouldReconnect) {
        reconnectTimer = setTimeout(connect, 3000)
      }
    }

    ws.onerror = () => {
      ws.close()
    }
  }

  function flushPendingMessages() {
    if (!ws || ws.readyState !== WebSocket.OPEN || !pendingMessages.length) {
      return
    }

    for (const payload of pendingMessages) {
      ws.send(JSON.stringify(payload))
    }
    pendingMessages = []
  }

  function _send(payload) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      pendingMessages.push(payload)
      if (!ws || ws.readyState === WebSocket.CLOSED) {
        connect()
      }
      return true
    }
    ws.send(JSON.stringify(payload))
    return true
  }

  function sendChat(input) {
    isLoading.value = true
    statusText.value = 'Đang kết nối...'
    _send({ type: 'chat', input })
  }

  function sendDocument(filename, fileB64, prompt) {
    isLoading.value = true
    statusText.value = 'Đang tải file...'
    _send({ type: 'document', filename, file: fileB64, prompt })
  }

  // Reconnect when conversation changes
  watch(conversationId, () => {
    shouldReconnect = true
    connect()
  })

  watch(userId, () => {
    shouldReconnect = true
    connect()
  })

  connect()

  onUnmounted(() => {
    shouldReconnect = false
    clearTimeout(reconnectTimer)
    if (ws) ws.close()
  })

  return { isLoading, statusText, wsReady, sendChat, sendDocument }
}
