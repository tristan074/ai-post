import axios from 'axios'
import { message } from 'ant-design-vue'

const apiClient = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const msg = error.response?.data?.detail || error.message || 'Unknown error'
    console.error('[API Error]', error.response?.status, msg)
    message.error(msg)
    return Promise.reject(error)
  },
)

export default apiClient
