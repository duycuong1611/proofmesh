import type { Analysis, Project, ProjectWithAnalysis } from './types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  })

  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null
    throw new Error(payload?.detail ?? `Request failed with status ${response.status}`)
  }
  return response.json() as Promise<T>
}

export const proofMeshApi = {
  listProjects: () => request<Project[]>('/projects'),
  createProject: (name: string, requirementsText: string) =>
    request<Project>('/projects', {
      method: 'POST',
      body: JSON.stringify({ name, requirements_text: requirementsText }),
    }),
  analyzeProject: (projectId: string, sourcePath: string) =>
    request<Analysis>(`/projects/${projectId}/analyze`, {
      method: 'POST',
      body: JSON.stringify({ source_path: sourcePath }),
    }),
  createDemo: () => request<ProjectWithAnalysis>('/projects/demo', { method: 'POST' }),
  reportUrl: (analysisId: string) => `${API_BASE_URL}/analyses/${analysisId}/report.md`,
}
