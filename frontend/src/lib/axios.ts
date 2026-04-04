import axios from 'axios'

/** 
 * Instância Axios pré-configurada para comunicação com o backend FastAPI.
 * 
 * - baseURL aponta para o proxy do Vite (/api → localhost:8000)
 * - Request interceptor injeta o Bearer token automaticamente
 * - Response interceptor trata 401 (redireciona p/ login) e 403 (limite de créditos)
 */
const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request Interceptor: injeta token de autenticação
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response Interceptor: trata erros globais
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Token expirado ou inválido → limpa estado e redireciona
      localStorage.removeItem('auth_token')
      localStorage.removeItem('auth_user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default api
