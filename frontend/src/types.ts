// 与后端 app/serializers.py 对应的前端类型（按实际使用字段定义）

export type Role = 'ad' | 'director' | 'script' | 'wardrobe' | 'props' | 'producer' | 'person'

export interface UserInfo {
  id: number
  username: string
  display_name: string
  role: Role
  dept: string | null
  person_id: number | null
}

export interface DemoAccount {
  username: string
  password: string
  display_name: string
  role: Role
  title: string
  duty: string
}

export interface Day {
  id: number
  date: string
  label: string
  status: 'active' | 'closed' | string
  note: string
  created_at: string
}

export interface Character {
  id: number
  code: string
  name: string
  profile: string
}

export interface Asset {
  id: number
  code: string
  name: string
  kind: 'prop' | 'costume' | 'character' | string
  owner_dept: string
  shared: boolean
  description: string
  reference_image: string | null
}

export interface StoryState {
  id: number
  scene_id: number
  code: string
  label: string
  story_order: number
  description: string
}

export interface ConfirmationPerson {
  user_id: number
  user_name: string
  username: string
  role: string
  dept: string | null
  result: 'confirmed' | 'mismatch'
  note: string
  image_url: string | null
  evidence_kind: string
  created_at: string
  id: number
}

export interface ReqState {
  requirement_id: number
  status: 'pending' | 'confirmed' | 'mismatch' | 'disputed' | 'stale' | string
  status_label: string
  cutoff: string | null
  valid_count: number
  superseded_count: number
  people: ConfirmationPerson[]
  change_count: number
}

export interface Requirement {
  id: number
  scene_id: number
  state_id: number
  code: string
  category: 'character' | 'costume' | 'prop' | 'action' | string
  title: string
  detail: string
  owner_dept: string
  sort_order: number
  active: boolean
  reference_image: string | null
  character_id: number | null
  asset_id: number | null
  asset: Asset | null
  character: Character | null
  state?: ReqState
}

export interface Scene {
  id: number
  code: string
  title: string
  story_order: number
  location: string
  time_label: string
  synopsis: string
  script_text: string
  reference_image: string | null
  states: StoryState[]
  requirements: Requirement[]
}

export interface ScriptBundle {
  scenes: Scene[]
  characters: Character[]
  assets: Asset[]
  days: Day[]
}

export interface ExceptionInfo {
  id: number
  shot_id: number
  shot_code: string | null
  shot_description: string | null
  requirement_id: number
  requirement_code: string | null
  requirement_title: string | null
  scene_code: string | null
  director_id: number
  director_name: string | null
  reason: string
  scope_note: string
  status: 'active' | 'revoked' | string
  applies_now: boolean
  created_at: string
  revoked_at: string | null
  revoke_reason: string
}

export interface EvalItem {
  requirement: Requirement
  state: ReqState
  exception: ExceptionInfo | null
  covered: boolean
  covered_by_exception: boolean
}

export interface Evaluation {
  shot_id: number
  can_start: boolean
  required_count: number
  confirmed_count: number
  exception_count: number
  blockers: {
    requirement_id: number
    code: string
    title: string
    category: string
    owner_dept: string
    status: string
    status_label: string
  }[]
  items: EvalItem[]
}

export interface Shot {
  id: number
  scene_id: number
  state_id: number
  code: string
  seq: number
  shot_size: string
  description: string
  planned_order: number
  status: string
  created_at: string
  scene_code: string | null
  scene_title: string | null
  scene_story_order: number | null
  state_label: string | null
  state_code: string | null
  evaluation?: Evaluation
}

export interface FieldNote {
  id: number
  day_id: number
  take_id: number | null
  author_id: number
  author_name: string
  kind: string
  content: string
  created_at: string
}

export interface Take {
  id: number
  shot_id: number
  day_id: number
  take_no: number
  code: string
  operator_id: number | null
  operator_name: string | null
  started_at: string
  stopped_at: string | null
  status: 'recording' | 'stopped' | string
  actual_performance: string
  usable_range: string
  deviation: string
  verdict: 'recorded' | 'usable' | 'retake' | 'failed' | string
  review_status: 'normal' | 'pending_review' | 'cleared' | 'reshoot' | string
  review_note: string
  exception_snapshot: {
    requirement_id: number
    requirement_code: string
    requirement_title: string
    exception_id: number
    exception_reason: string
  }[]
  created_at: string
  shot_code: string | null
  shot_description: string | null
  shot_size: string | null
  scene_id: number
  scene_code: string | null
  scene_title: string | null
  story_order: number | null
  state_id: number
  state_label: string | null
  day_date: string | null
  notes: FieldNote[]
}

export interface Change {
  id: number
  day_id: number
  asset_id: number | null
  asset_name: string | null
  requirement_id: number | null
  requirement_title: string | null
  registered_by: number
  registered_by_name: string
  kind: string
  title: string
  description: string
  before_desc: string
  after_desc: string
  occurred_at: string
  registered_at: string
  reported_late: boolean
  found_note: string
  affected_requirement_ids: number[]
}

export interface ReqTodo {
  requirement_id: number
  code: string
  title: string
  category: string
  owner_dept: string
  scene_code: string
  state_label: string
  status: string
  status_label: string
}

export interface BoardStats {
  shot_count: number
  take_count: number
  recording_count: number
  pending_review_count: number
  disputed_count: number
  todo_count: number
}

export interface Board {
  day: Day
  shots: Shot[]
  disputed: { requirement: Requirement; shot_ids: number[] }[]
  pending_takes: Take[]
  recording_take: Take | null
  requirement_todos: ReqTodo[]
  stats: BoardStats
}

export interface Todos {
  user: UserInfo
  requirement_todos: ReqTodo[]
  review_todos: Take[]
  recording_take: Take | null
  counts: { requirement: number; review: number }
}

export interface ReviewNodeShot {
  shot: Shot
  takes: Take[]
  usable_count: number
  has_pending: boolean
  has_failed: boolean
  has_exception: boolean
}

export interface StoryNode {
  scene_id: number
  scene_code: string
  scene_title: string
  story_order: number
  location: string
  time_label: string
  reference_image: string | null
  state_id: number
  state_code: string
  state_label: string
  state_description: string
  chain_status: 'connected' | 'review' | 'missing' | string
  shots: ReviewNodeShot[]
}

export interface ReviewBundle {
  day_id: number
  story_nodes: StoryNode[]
  shoot_order: Take[]
  summary: {
    node_count: number
    connected: number
    review: number
    missing: number
    take_count: number
    pending_count: number
    failed_count: number
  }
}

export interface Checkpoint {
  beat: string
  title: string
  passed: boolean
  expectation: string
  actual: string
  extra: Record<string, unknown>
}

export interface DemoReport {
  title: string
  day: Day
  all_checkpoints_passed: boolean
  checkpoints: Checkpoint[]
  final: {
    permissions: {
      shot_code: string
      scene: string
      state: string
      can_start: boolean
      required: number
      confirmed: number
      exceptions: number
      blockers: string[]
    }[]
    pending_review_takes: { code: string; shot: string; review_status: string; review_note: string }[]
    department_todos: ReqTodo[]
    review_todos_count: number
    stats: BoardStats
    story_chain: ReviewBundle['summary']
    shoot_order_codes: string[]
  }
}

export interface SimRow {
  start_no: number
  changed_codes: string[]
  fresh_checks: number
  reused_bindings: number
  evaluations: number
  wait_seconds: number
  note: string
}

export interface SimulationResult {
  title: string
  assumptions: Record<string, number | string>
  adopted_protocol: string
  full_check: {
    name: string
    confirm_events: number
    new_observations: number
    reused_bindings: number
    model_wait_seconds: number
    model_wait_minutes: number
    rows: { start_no: number; checked_items: number; confirm_events: number; wait_seconds: number }[]
    drawback: string
  }
  reuse: {
    name: string
    confirm_events: number
    first_binding: number
    supplementary_after_changes: number
    new_observations: number
    reused_bindings: number
    item_start_evaluations: number
    check_wait_seconds: number
    check_wait_minutes: number
    maintenance_seconds: number
    maintenance_minutes: number
    total_overhead_seconds: number
    total_overhead_minutes: number
    rows: SimRow[]
    change_log: {
      before_start: number
      changed_items: string[]
      registered_by_dept: string
      propagated_requirements: string[]
      registration_seconds: number
      propagation_seconds: number
      timing: string
    }[]
    boundary_rules: string[]
  }
  comparison: {
    confirm_event_reduction: number
    confirm_event_ratio: number
    wait_reduction_minutes: number
    headline: string
  }
}

// =====================================================================
//  Feature 5：演职员署名核对 与 实际放映交付
// =====================================================================

export interface PersonInfo {
  id: number
  code: string
  identity_note: string
  current_name: string | null
  current_name_confirmation_id: number | null
}

export interface NameConfirmation {
  id: number
  person_id: number
  name_text: string
  confirmed_by: number
  confirmed_by_name: string | null
  note: string
  created_at: string
}

export interface JobGroup {
  id: number
  code: string
  label: string
  group_order: number
  approved_by_name: string | null
}

export interface CreditContract {
  id: number
  person_id: number
  person_code: string | null
  person_name: string | null
  job_group_id: number
  job_group_label: string | null
  group_order: number
  job_title: string
  basis: 'participation' | 'on_screen'
  contract_no: string
  clause_text: string
  seq_in_group: number
  status: 'active' | 'excluded' | string
}

export interface Contribution {
  id: number
  person_id: number
  contract_id: number
  take_id: number
  take_code: string | null
  start_sec: number
  end_sec: number
  note: string
  registered_by_name: string | null
  created_at: string
}

export interface ContributionEvidence {
  contribution_id: number
  take_id: number
  take_code: string
  range: [number, number]
  note: string
  intersections: { used: [number, number]; intersection: [number, number]; entry_seq: number }[]
  adopted: boolean
}

export interface CreditCandidate {
  contract_id: number
  person_id: number
  person_code: string
  name_text: string | null
  job_group_id: number
  job_group_label: string
  group_order: number
  job_title: string
  basis: 'participation' | 'on_screen'
  seq_in_group: number
  contract_no: string
  status: 'ok' | 'no_evidence' | 'participation'
  evidence: ContributionEvidence[]
  adopted_evidence_count: number
}

export interface CreditDispute {
  id: number
  kind: 'no_evidence' | 'ordering'
  person_id: number | null
  person_name: string | null
  contract_id: number | null
  detail: string
  status: 'open' | 'resolved'
  resolution_action: string
  resolution_note: string
  resolved_by_name: string | null
  resolved_at: string | null
  created_at: string
}

export interface EditEntry {
  id: number
  seq: number
  take_id: number
  take_code: string | null
  use_start_sec: number
  use_end_sec: number
  label: string
}

export interface EditList {
  id: number
  version: number
  status: 'draft' | 'adopted' | 'superseded'
  note: string
  adopted_by_name: string | null
  adopted_min: number | null
  entries: EditEntry[]
  total_seconds: number
}

export interface CreditLine {
  id: number
  person_id: number
  person_code: string | null
  name_text: string
  job_title: string
  job_group_label: string | null
  group_order: number
  seq_in_group: number
  basis: string
  contract_id: number
  name_confirmation_id: number
  evidence: {
    contribution_id: number
    take_id: number
    take_code: string
    range: [number, number]
    intersections: { used: [number, number]; intersection: [number, number]; entry_seq: number }[]
  }[]
  current_name: string | null
}

export interface CreditRoll {
  id: number
  version: number
  status: 'adopted' | 'superseded'
  note: string
  edit_list_id: number
  edit_list_version: number | null
  adopted_by_name: string | null
  adopted_min: number
  lines: CreditLine[]
}

export interface CreditsOverview {
  persons: PersonInfo[]
  contracts: CreditContract[]
  contributions: Contribution[]
  candidates: CreditCandidate[]
  disputes: CreditDispute[]
  job_groups: JobGroup[]
  name_confirmations: NameConfirmation[]
  edit_lists: EditList[]
  adopted_edit_list_id: number | null
  rolls: CreditRoll[]
  clock_minutes: number
}

// ---------- 放映交付 ----------

export interface PrepJob {
  id: number
  roll_id: number
  roll_version: number | null
  edit_list_id: number
  start_min: number
  finish_min: number
  page_count: number
  status: 'running' | 'done'
  object_id: number | null
  object_version: number | null
}

export interface ObjectPage {
  page: number
  kind: 'feature' | 'credits'
  title: string
  timeline_window?: [number, number]
  take_markers?: { take_code: string; use_range: [number, number]; entry_seq: number; label: string }[]
  lines?: { name_text: string; job_title: string; job_group_id: number; person_id: number; basis: string }[]
}

export interface ScreeningObjectInfo {
  id: number
  version_no: number
  roll_id: number
  roll_version: number | null
  edit_list_id: number
  edit_list_version: number | null
  content_hash: string
  feature_pages: number
  credits_pages: number
  status: 'preparing' | 'ready'
  created_min: number
  ready_min: number | null
  pages?: ObjectPage[]
}

export interface DeliveryInfo {
  id: number
  object_id: number
  object_version: number | null
  point_id: number
  point_code: string | null
  point_name: string | null
  status: 'sent' | 'received' | 'verified' | 'installed' | 'rejected' | 'superseded'
  tamper: string
  verify_log: { check: string; passed: boolean; detail: string }[]
  reject_reason: string
  sent_min: number
  received_min: number | null
  verified_min: number | null
  installed_min: number | null
}

export interface PlaybackInfo {
  id: number
  point_id: number
  point_name: string | null
  object_id: number
  object_version: number | null
  started_min: number
  pages_played: number[]
  names_seen: { name_text: string; job_title: string; person_id: number; page: number }[]
  is_current: boolean
  created_at: string
}

export interface ScreeningPointInfo {
  id: number
  code: string
  name: string
  player_note: string
  installed_object_id: number | null
  installed_version: number | null
  installed_roll_version: number | null
  installed_is_latest: boolean
  latest_ready_version: number | null
  deliveries: DeliveryInfo[]
  playbacks: PlaybackInfo[]
}

export interface CorrectionInfo {
  id: number
  kind: string
  person_id: number | null
  summary: string
  old_text: string
  new_text: string
  ready_min: number
  deadline_min: number
  playable_min: number | null
  status: 'open' | 'playable'
  used_minutes: number | null
  within_limit: boolean
  overdue: boolean
  roll_id: number | null
  object_id: number | null
  created_at: string
}

export interface ScreeningState {
  clock_minutes: number
  protocol: {
    kind: string
    label: string
    feature_pages: number
    credits_pages: number
    page_minutes: number
    prep_total_minutes: number
    correction_limit_minutes: number
    player_deployment_minutes: number
    component_route_deployment_minutes: number
    notes: string[]
  }
  prep_jobs: PrepJob[]
  objects: ScreeningObjectInfo[]
  points: ScreeningPointInfo[]
  corrections: CorrectionInfo[]
}

export interface PlaybackTrace {
  playback_id: number
  object_version: number | null
  is_current: boolean
  names: {
    name_text: string
    job_title: string
    page: number
    person_code: string | null
    contract: { contract_no: string; basis: string; clause_text: string; seq_in_group: number } | null
    evidence: CreditLine['evidence']
    name_confirmation: { id: number; name_text: string; confirmed_by: number; created_at: string } | null
    edit_list_version: number | null
    roll_version: number | null
    object_version: number | null
  }[]
}

export interface CreditsDemoReport {
  title: string
  day: { id: number; date: string; label: string }
  all_checkpoints_passed: boolean
  checkpoints: {
    beat: string
    title: string
    passed: boolean
    expectation: string
    actual: string
    extra: Record<string, unknown>
  }[]
  final: {
    clock_minutes: number
    edit_list_versions: { version: number; status: string; entries: number }[]
    roll_versions: { version: number; status: string; lines: number }[]
    objects: { version_no: number; status: string; ready_min: number | null; pages: number; hash: string }[]
    corrections: CorrectionInfo[]
    points: {
      code: string
      name: string
      installed_version: number | null
      is_latest: boolean
      deliveries: { id: number; object_id: number; object_version: number | null; status: string; tamper: string }[]
    }[]
    name_confirmations: { id: number; person_id: number; name_text: string }[]
  }
}
