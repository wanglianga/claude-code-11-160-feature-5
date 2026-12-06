// 统一 API 客户端：token 存 localStorage，401 时清理并通知应用回到登录页。
import type {
  Board, Change, DemoAccount, DemoReport, ExceptionInfo, Requirement, ScriptBundle,
  SimulationResult, Take, Todos, UserInfo, ReviewBundle, Day,
  CreditsOverview, Contribution, NameConfirmation, CreditDispute, EditList, CreditRoll,
  ScreeningState, PrepJob, DeliveryInfo, PlaybackInfo, PlaybackTrace, CreditsDemoReport,
} from './types'

const TOKEN_KEY = 'continuity_token'
const USER_KEY = 'continuity_user'
export const DAY_KEY = 'continuity_day_id'

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}
export function saveSession(token: string, user: UserInfo) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}
export function getSavedUser(): UserInfo | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as UserInfo) : null
  } catch {
    return null
  }
}
export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export class ApiError extends Error {
  status: number
  data: unknown
  constructor(message: string, status: number, data: unknown) {
    super(message)
    this.status = status
    this.data = data
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) {
    const detail = data?.detail
    let message: string
    if (typeof detail === 'string') message = detail
    else if (detail && typeof detail === 'object') message = detail.message || '请求被拒绝'
    else message = `请求失败（HTTP ${res.status}）`
    if (res.status === 401) {
      clearSession()
      window.dispatchEvent(new Event('continuity:unauthorized'))
    }
    throw new ApiError(message, res.status, data)
  }
  return data as T
}

const qs = (params: Record<string, string | number | undefined | null>) => {
  const sp = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') sp.set(k, String(v))
  })
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const api = {
  demoAccounts: () => request<{ accounts: DemoAccount[] }>('GET', '/api/auth/demo-accounts'),
  login: (username: string, password: string) =>
    request<{ ok: boolean; token: string; user: UserInfo }>('POST', '/api/auth/login', { username, password }),
  me: () => request<UserInfo>('GET', '/api/auth/me'),

  script: () => request<ScriptBundle>('GET', '/api/meta/script'),
  days: () => request<Day[]>('GET', '/api/meta/days'),
  createScene: (b: unknown) => request('POST', '/api/meta/scenes', b),
  patchScene: (id: number, b: unknown) => request('PATCH', `/api/meta/scenes/${id}`, b),
  createState: (sceneId: number, b: unknown) => request('POST', `/api/meta/scenes/${sceneId}/states`, b),
  patchState: (id: number, b: unknown) => request('PATCH', `/api/meta/states/${id}`, b),
  createRequirement: (b: unknown) => request<Requirement>('POST', '/api/meta/requirements', b),
  patchRequirement: (id: number, b: unknown) => request<Requirement>('PATCH', `/api/meta/requirements/${id}`, b),
  createShot: (b: unknown) => request('POST', '/api/meta/shots', b),
  patchShot: (id: number, b: unknown) => request('PATCH', `/api/meta/shots/${id}`, b),
  createDay: (b: unknown) => request<Day>('POST', '/api/meta/days', b),
  activateDay: (id: number) => request<Day>('POST', `/api/meta/days/${id}/activate`),
  closeDay: (id: number) => request<Day>('POST', `/api/meta/days/${id}/close`, {}),

  board: (dayId?: number | null, shotId?: number | null) =>
    request<Board>('GET', `/api/board${qs({ day_id: dayId, shot_id: shotId })}`),
  todos: (dayId?: number | null) => request<Todos>('GET', `/api/todos${qs({ day_id: dayId })}`),
  review: (dayId?: number | null) => request<ReviewBundle>('GET', `/api/review${qs({ day_id: dayId })}`),

  confirm: (b: { day_id: number; requirement_id: number; result: 'confirmed' | 'mismatch'; note?: string }) =>
    request<{ confirmation: unknown; requirement_state: Requirement['state'] }>('POST', '/api/confirmations', b),
  changes: (dayId: number) => request<Change[]>('GET', `/api/changes${qs({ day_id: dayId })}`),
  createChange: (b: unknown) =>
    request<{ change: Change; affected_requirement_ids: number[]; affected_shot_ids: number[]; flagged_take_ids: number[] }>(
      'POST', '/api/changes', b,
    ),

  exceptions: () => request<ExceptionInfo[]>('GET', '/api/exceptions'),
  createException: (b: { shot_id: number; requirement_id: number; reason: string; scope_note?: string }) =>
    request<ExceptionInfo>('POST', '/api/exceptions', b),
  revokeException: (id: number, reason: string) =>
    request<ExceptionInfo>('POST', `/api/exceptions/${id}/revoke`, { reason }),

  takes: (params: { day_id?: number; shot_id?: number; review_status?: string } = {}) =>
    request<Take[]>('GET', `/api/takes${qs(params)}`),
  startTake: (shotId: number, dayId: number) =>
    request<Take>('POST', `/api/takes/shots/${shotId}/start`, { day_id: dayId }),
  stopTake: (takeId: number, b: unknown) => request<Take>('POST', `/api/takes/${takeId}/stop`, b),
  addNote: (takeId: number, content: string, kind = 'on_site') =>
    request<Take>('POST', `/api/takes/${takeId}/notes`, { content, kind }),
  reviewTake: (takeId: number, action: 'clear' | 'reshoot', note: string) =>
    request<Take>('POST', `/api/takes/${takeId}/review`, { action, note }),

  runDemo: () => request<DemoReport>('POST', '/api/demo/run'),
  reset: () => request<{ ok: boolean; message: string }>('POST', '/api/admin/reset'),
  simulation: () => request<SimulationResult>('GET', '/api/simulation/run'),

  // ---------- Feature 5：署名核对 ----------
  creditsOverview: () => request<CreditsOverview>('GET', '/api/credits/overview'),
  createContribution: (b: { person_id: number; contract_id: number; take_id: number; start_sec: number; end_sec: number; note?: string }) =>
    request<Contribution>('POST', '/api/credits/contributions', b),
  confirmName: (b: { person_id: number; name_text: string; note?: string }) =>
    request<NameConfirmation>('POST', '/api/credits/names/confirm', b),
  resolveDispute: (id: number, b: { action: string; note: string }) =>
    request<CreditDispute>('POST', `/api/credits/disputes/${id}/resolve`, b),
  approveOrderPlan: (b: { group_orders: Record<string, unknown>[]; seq_updates: Record<string, unknown>[] }) =>
    request<{ resolved_dispute_ids: number[] }>('POST', '/api/credits/order-plan', b),
  createEditList: (b: { entries: Record<string, unknown>[]; note?: string }) =>
    request<EditList>('POST', '/api/edit/lists', b),
  adoptEditList: (id: number) => request<EditList>('POST', `/api/edit/lists/${id}/adopt`, {}),
  adoptRoll: (note: string) => request<CreditRoll>('POST', '/api/credits/rolls/adopt', { note }),

  // ---------- Feature 5：放映交付 ----------
  screeningState: () => request<ScreeningState>('GET', '/api/screening/state'),
  advanceClock: (minutes: number) =>
    request<{ minutes: number; completed: { prep_job_id: number; object_id: number; version_no: number }[] }>(
      'POST', '/api/screening/clock/advance', { minutes }),
  startPrep: (rollId: number) => request<PrepJob>('POST', '/api/screening/preps', { roll_id: rollId }),
  deliverObject: (objectId: number, b: { point_ids?: number[]; tamper?: string }) =>
    request<DeliveryInfo[]>('POST', `/api/screening/objects/${objectId}/deliver`, b),
  receiveDelivery: (id: number) => request<DeliveryInfo>('POST', `/api/screening/deliveries/${id}/receive`, {}),
  verifyDelivery: (id: number) => request<DeliveryInfo>('POST', `/api/screening/deliveries/${id}/verify`, {}),
  installDelivery: (id: number) => request<DeliveryInfo>('POST', `/api/screening/deliveries/${id}/install`, {}),
  playPoint: (pointId: number) => request<PlaybackInfo>('POST', `/api/screening/points/${pointId}/play`, {}),
  playbackTrace: (id: number) => request<PlaybackTrace>('GET', `/api/screening/playbacks/${id}/trace`),
  runCreditsDemo: () => request<CreditsDemoReport>('POST', '/api/demo/credits-run'),
}

export function selectedDayId(): number | null {
  const v = localStorage.getItem(DAY_KEY)
  return v ? Number(v) : null
}
export function setSelectedDayId(id: number) {
  localStorage.setItem(DAY_KEY, String(id))
  window.dispatchEvent(new Event('continuity:day'))
}
