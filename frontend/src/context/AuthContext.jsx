import { useEffect, useState } from 'react'

import { authApi } from '../api/auth.js'

import { AuthContext } from './authContext.js'

const TOKEN_KEY = 'studyplanner_access_token'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(
    () => sessionStorage.getItem(TOKEN_KEY),
  )

  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState(null)

  useEffect(() => {
    let active = true

    async function restoreSession() {
      setLoading(true)
      setAuthError(null)

      if (!token) {
        setUser(null)
        setLoading(false)
        return
      }

      try {
        const verification = await authApi.verify(token)

        if (!verification.valid) {
          const error = new Error('Недійсний токен')
          error.status = 401
          throw error
        }

        const profile = await authApi.getProfile(token)

        if (active) {
          setUser(profile)
        }
      } catch (error) {
        if (!active) return

        setUser(null)

        if (error.status === 401 || error.status === 403) {
          sessionStorage.removeItem(TOKEN_KEY)
          setToken(null)
        } else {
          setAuthError(error.message)
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    restoreSession()

    return () => {
      active = false
    }
  }, [token])

  async function register(data) {
    return authApi.register(data)
  }

  async function login(credentials) {
    const response = await authApi.login(credentials)

    sessionStorage.setItem(
      TOKEN_KEY,
      response.access_token,
    )

    setAuthError(null)
    setLoading(true)
    setToken(response.access_token)

    return response
  }

  async function logout() {
    if (token) {
      await authApi.logout(token)
    }

    sessionStorage.removeItem(TOKEN_KEY)

    setToken(null)
    setUser(null)
    setAuthError(null)
  }

  async function updateProfile(data) {
    const updatedUser = await authApi.updateProfile(
      token,
      data,
    )

    setUser(updatedUser)

    return updatedUser
  }

  const value = {
    token,
    user,
    loading,
    authError,
    isAuthenticated: Boolean(token && user),
    register,
    login,
    logout,
    updateProfile,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
