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

    searchUsers(token, query) {
        const params = new URLSearchParams({ query })
        return apiRequest('auth', `/api/v1/users/search?${params.toString()}`, {
            token,
        })
    },

    getRoles(token) {
        return apiRequest('auth', '/api/v1/roles', {
            token,
        })
    },

    grantResourceAccess(token, data) {
        return apiRequest('auth', '/api/v1/roles/access', {
            method: 'POST',
            token,
            body: data,
        })
    },

    listResourceAccess(token, resourceId) {
        return apiRequest(
            'auth',
            `/api/v1/roles/access/resource/${encodeURIComponent(resourceId)}`,
            { token },
        )
    },

    listMySharedAccess(token) {
        return apiRequest('auth', '/api/v1/roles/access/my', {
            token,
        })
    },

    updateResourceAccess(token, accessId, roleName) {
        return apiRequest(
            'auth',
            `/api/v1/roles/access/${encodeURIComponent(accessId)}`,
            {
                method: 'PATCH',
                token,
                body: { role_name: roleName },
            },
        )
    },

    revokeResourceAccess(token, accessId) {
        return apiRequest(
            'auth',
            `/api/v1/roles/access/${encodeURIComponent(accessId)}`,
            {
                method: 'DELETE',
                token,
            },
        )
    },
}