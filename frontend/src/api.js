const rawBase = import.meta.env.VITE_API_URL || 'http://localhost:8000'
export const API_URL = rawBase.replace(/\/$/, '')

export function resolveMediaUrl(path) {
  if (!path) return ''
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  return `${API_URL}${path.startsWith('/') ? '' : '/'}${path}`
}

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
    ...options,
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg
      } else if (typeof data.detail === 'string') {
        message = data.detail
      }
    } catch {
      // Keep default status message
    }
    throw new Error(message)
  }

  if (response.status === 204) return null
  return response.json()
}

export const api = {
  health: () => request('/health'),
  presets: () => request('/api/presets'),
  stats: () => request('/api/stats'),
  credits: (refresh = false) =>
    request(`/api/providers/credits${refresh ? '?refresh=true' : ''}`),

  listProjects: ({ search = '', status = 'all', style = 'all' } = {}) => {
    const params = new URLSearchParams()
    if (search.trim()) params.set('search', search.trim())
    if (status && status !== 'all') params.set('status', status)
    if (style && style !== 'all') params.set('style', style)
    const qs = params.toString()
    return request(`/api/projects${qs ? `?${qs}` : ''}`)
  },
  getProject: (id) => request(`/api/projects/${id}`),
  getProjectStatus: (id) => request(`/api/projects/${id}/status`),
  createProject: (payload) =>
    request('/api/projects', { method: 'POST', body: JSON.stringify(payload) }),
  updateProject: (id, payload) =>
    request(`/api/projects/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteProject: (id) => request(`/api/projects/${id}`, { method: 'DELETE' }),
  duplicateProject: (id) => request(`/api/projects/${id}/duplicate`, { method: 'POST' }),
  generateProject: (id, options = {}) =>
    request(`/api/projects/${id}/generate`, {
      method: 'POST',
      body: JSON.stringify(options),
    }),

  generateScript: (payload) =>
    request('/api/scripts/generate', { method: 'POST', body: JSON.stringify(payload) }),
  previewScenes: (payload) =>
    request('/api/scripts/preview-scenes', { method: 'POST', body: JSON.stringify(payload) }),

  createScene: (projectId, payload) =>
    request(`/api/projects/${projectId}/scenes`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateScene: (projectId, sceneId, payload) =>
    request(`/api/projects/${projectId}/scenes/${sceneId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteScene: (projectId, sceneId) =>
    request(`/api/projects/${projectId}/scenes/${sceneId}`, { method: 'DELETE' }),
  reorderScenes: (projectId, sceneIds) =>
    request(`/api/projects/${projectId}/scenes/reorder`, {
      method: 'POST',
      body: JSON.stringify({ scene_ids: sceneIds }),
    }),
  regenerateSceneVisual: (projectId, sceneId) =>
    request(`/api/projects/${projectId}/scenes/${sceneId}/regenerate`, {
      method: 'POST',
    }),

  render: (id, options) => request('/api/projects/' + id + '/render', {
    method: 'POST', body: JSON.stringify(options),
  }),
  videoUrl: (id) => API_URL + '/api/projects/' + id + '/video',
  captionsUrl: (projectId) => `${API_URL}/api/projects/${projectId}/captions`,
  exportUrl: (projectId) => `${API_URL}/api/projects/${projectId}/export`,
}
