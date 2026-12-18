export interface Summary {
  total_rows: number
  valid_rows: number
  excluded_rows: number
  reasons: Record<string, number>
}

export interface Dataset {
  id: string
  filename: string
  status: 'draft' | 'ready'
  uploaded_at: number
  record_count: number
  is_demo: boolean
  processing_summary: Summary | null
}

export interface Library {
  items: Dataset[]
  selected_id: string | null
}

export interface Preview extends Dataset {
  columns: string[]
  rows: Array<Array<string | number | boolean | null>>
  mapping: Record<string, string>
  required_fields: string[]
  optional_fields: string[]
}

export interface Quality extends Summary {
  issue_offset: number
  issues: Array<{ row: number; reasons: string[] }>
}

export interface MappingOptions {
  mapping: Record<string, string>
  date_format: string
  exclude_invalid: boolean
}

const prefix = '/api/datasets'
const fallback = 'The dataset request failed. Check the connection and try again.'

async function request<T>(path: string, method = 'GET', body?: MappingOptions): Promise<T> {
  const response = await fetch(prefix + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    credentials: 'same-origin',
    cache: 'no-store',
  }).catch(() => { throw new Error(fallback) })

  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new Error(typeof payload?.detail === 'string' ? payload.detail : fallback)
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

export function uploadFile(file: File, onProgress: (percent: number) => void): Promise<Dataset> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', prefix + '/upload?filename=' + encodeURIComponent(file.name))
    xhr.responseType = 'json'
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round(100 * event.loaded / event.total))
    }
    xhr.onerror = () => reject(new Error(fallback))
    xhr.onload = () => {
      if (xhr.status === 201 && xhr.response) resolve(xhr.response)
      else reject(new Error(typeof xhr.response?.detail === 'string' ? xhr.response.detail : fallback))
    }
    xhr.send(file)
  })
}

export const listDatasets = () => request<Library>('')
export const loadPreview = (id: string, offset = 0) => request<Preview>(`/${id}/preview?offset=${offset}`)
export const reviewDataset = (id: string, options: MappingOptions, offset = 0) =>
  request<Quality>(`/${id}/quality?offset=${offset}`, 'POST', options)
export const loadQuality = (id: string, offset = 0) => request<Quality>(`/${id}/quality?offset=${offset}`)
export const importDataset = (id: string, options: MappingOptions) => request<Dataset>(`/${id}/import`, 'POST', options)
export const selectDataset = (id: string) => request<void>(`/${id}/select`, 'POST')
export const deleteDataset = (id: string) => request<void>(`/${id}`, 'DELETE')

export const loadDemo = () => request<Dataset>('/demo', 'POST')
