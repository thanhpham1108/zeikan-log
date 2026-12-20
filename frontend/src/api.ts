import type { components } from './schema'
export type S = components['schemas']
export type HSTarget = {
  jobId: string
  draftId: string
  lineId: string
  revision: number
  label: string
  description: string
}
export type HSPick = { entry: S['Entry']; messageId: string }
type Init = { method?: string; body?: unknown; signal?: AbortSignal; key?: string; bytes?: boolean }
const base = import.meta.env.DEV ? '/api/v1' : 'https://zeikan-api.thanhpham1108-work.workers.dev/api/v1'
const sessionKey = 'zeikan.access'
let token = sessionStorage.getItem(sessionKey) || ''
export function setSession(next = '') {
  token = next
  if (next) sessionStorage.setItem(sessionKey, next)
  else sessionStorage.removeItem(sessionKey)
}
export const hasSession = () => !!token
export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
    description: string,
  ) {
    super(description)
  }
}
export function message(e: unknown) {
  if (e instanceof ApiError) return e.message
  if (e instanceof DOMException && e.name === 'TimeoutError')
    return 'Máy chủ phản hồi chậm. Kiểm tra trạng thái trước khi gửi lại.'
  if (e instanceof TypeError) return 'Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.'
  return e instanceof Error ? e.message : 'Thao tác chưa hoàn tất. Vui lòng thử lại.'
}
function describe(status: number, detail: unknown): string {
  if (status === 429) return 'Đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau một phút.'
  if (status >= 500) return 'Máy chủ tạm thời chưa sẵn sàng. Vui lòng thử lại.'
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const key = detail[0]?.loc?.filter((x: string) => !['body', 'fields'].includes(x)).join(' / ')
    return key ? 'Kiểm tra lại trường ' + key + '.' : 'Một số trường chưa đúng định dạng.'
  }
  if (status === 409) return 'Hồ sơ vừa thay đổi. Tải lại dữ liệu rồi kiểm tra trước khi sửa tiếp.'
  if (status === 422) return 'Cần kiểm tra dữ liệu trước khi tiếp tục.'
  return 'Yêu cầu chưa hoàn tất (HTTP ' + status + ').'
}
export async function api<T>(path: string, init: Init = {}): Promise<T> {
  const sent = token
  const headers = new Headers()
  if (sent && path !== '/auth/login') headers.set('Authorization', 'Bearer ' + sent)
  if (init.key) headers.set('Idempotency-Key', init.key)
  const form = init.body instanceof FormData
  const data =
    init.body === undefined ? undefined : form ? (init.body as FormData) : JSON.stringify(init.body)
  if (data !== undefined && !form) headers.set('Content-Type', 'application/json')
  const timeout = AbortSignal.timeout(form ? 150000 : 45000)
  const response = await fetch(base + path, {
    method: init.method ?? (data === undefined ? 'GET' : 'POST'),
    headers,
    body: data,
    credentials: 'omit',
    cache: 'no-store',
    redirect: 'error',
    signal: init.signal ? AbortSignal.any([timeout, init.signal]) : timeout,
  })
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail
    if (response.status === 401 && path !== '/auth/login' && sent && sent === token) {
      setSession()
      window.dispatchEvent(new Event('zeikan:expired'))
    }
    throw new ApiError(response.status, detail, describe(response.status, detail))
  }
  if (response.status === 204) return undefined as T
  return init.bytes ? ((await response.blob()) as T) : await response.json()
}
export function requestKey() {
  return crypto.randomUUID()
}
export function upload(jobId: string, files: File[], key: string) {
  const body = new FormData()
  files.forEach((f) => body.append('files', f, f.name))
  return api<S['UploadResult']>('/jobs/' + jobId + '/files', { body, key })
}
export function receipt(result: S['UploadResult']): string {
  const notes: string[] = []
  const reused = result.files.filter((f) => 'duplicate' in f && f.duplicate).length
  if (reused) notes.push('Đã nhận diện ' + reused + ' tệp trùng và dùng lại nội dung đã lưu.')
  for (const f of result.files) if (f.state === 'REJECTED') notes.push(f.filename + ' — ' + f.error)
  return notes.join(' ')
}
export function uploadError(err: unknown) {
  if (
    err instanceof ApiError &&
    err.status === 422 &&
    err.detail &&
    typeof err.detail === 'object' &&
    'files' in err.detail &&
    Array.isArray(err.detail.files)
  ) {
    return err.detail.files.map((f) => f.filename + ' — ' + f.error).join(' ')
  }
  return message(err)
}
export async function download(id: string, name: string) {
  const data = await api<Blob>('/files/' + id + '/content', { bytes: true })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(data)
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 30000)
}
