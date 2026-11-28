class WebSocketService {
  constructor() {
    this.ws = null
    this.shouldReconnect = false
    this.retryDelay = 1000
    this.retryTimer = null
    this.onMessageCallback = null
    this.onStatusChangeCallback = null
  }

  onMessage(callback) {
    this.onMessageCallback = callback
  }

  onStatusChange(callback) {
    this.onStatusChangeCallback = callback
  }

  _status(status) {
    this.onStatusChangeCallback?.(status)
  }

  connect() {
    this.shouldReconnect = true
    this._open()
  }

  _open() {
    if (!this.shouldReconnect || (this.ws && [WebSocket.OPEN, WebSocket.CONNECTING].includes(this.ws.readyState))) return
    this._status('connecting')
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    this.ws = new WebSocket(`${protocol}//${window.location.host}/ws/monitoring`)
    this.ws.onopen = () => {
      this.retryDelay = 1000
      this._status('connected')
    }
    this.ws.onmessage = (event) => {
      try {
        this.onMessageCallback?.(JSON.parse(event.data))
      } catch {
        this._status('error')
      }
    }
    this.ws.onerror = () => this._status('error')
    this.ws.onclose = () => {
      this._status('disconnected')
      if (this.shouldReconnect) {
        this.retryTimer = window.setTimeout(() => {
          this.retryDelay = Math.min(this.retryDelay * 1.5, 15000)
          this._open()
        }, this.retryDelay)
      }
    }
  }

  send(data) {
    if (this.ws?.readyState === WebSocket.OPEN && this.ws.bufferedAmount < 1_000_000) {
      this.ws.send(JSON.stringify(data))
      return true
    }
    return false
  }

  disconnect() {
    this.shouldReconnect = false
    window.clearTimeout(this.retryTimer)
    if (this.ws) {
      this.ws.onclose = null
      this.ws.close(1000, 'Monitoring stopped')
      this.ws = null
    }
    this._status('disconnected')
  }
}

export default new WebSocketService()
