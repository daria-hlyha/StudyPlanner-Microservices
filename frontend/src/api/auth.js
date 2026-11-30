import { apiRequest } from './client.js'

export const authApi = {
  register(data) {
    return apiRequest('auth', '/api/v1/auth/register', {
      method: 'POST',
      body: data,
    })
  },

  login(data) {
    return apiRequest('auth', '/api/v1/auth/login', {
      method: 'POST',
      body: data,
    })
  },

  logout(token) {
    return apiRequest('auth', '/api/v1/auth/logout', {
      method: 'POST',
      token,
    })
  },

  verify(token) {
    return apiRequest('auth', '/api/v1/auth/verify', {
      token,
    })
  },

  getProfile(token) {
    return apiRequest('auth', '/api/v1/users/me', {
      token,
    })
  },

  updateProfile(token, data) {
    return apiRequest('auth', '/api/v1/users/me', {
      method: 'PATCH',
      token,
      body: data,
    })
  },
}