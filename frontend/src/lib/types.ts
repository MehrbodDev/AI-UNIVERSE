export interface UserPublic {
  email: string;
  display_name: string | null;
  role: string;
  email_verified: boolean;
  created_at: string;
}

export interface AuthResponse {
  user: UserPublic;
  csrf_token: string;
}

export interface RegistrationResponse {
  status: "verification_required";
  email: string;
  verification_token: string | null;
}

export interface ProviderStatus {
  id: string;
  name: string;
  company: string;
  catalog_status: string;
  lifecycle_status: string;
  implemented: boolean;
  configured: boolean;
  registered: boolean;
  available: boolean;
  enabled: boolean;
  has_api_key: boolean;
  mock_tested: boolean;
  live_verified: boolean;
  verification_status: string;
  model: string | null;
  reason: string;
}

export interface ProviderListResponse {
  providers: ProviderStatus[];
  total: number;
  registered: number;
  available: number;
}

export type WorkspaceModule =
  | "chat"
  | "arena"
  | "research"
  | "classroom"
  | "code"
  | "creative"
  | "agents"
  | "knowledge";

export interface ConversationSummary {
  id: string;
  title: string;
  module: WorkspaceModule;
  provider_ids: string[];
  archived: boolean;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationListResponse {
  conversations: ConversationSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface MessagePublic {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  provider: string | null;
  model: string | null;
  status: "success" | "error" | "pending";
  error_code: string | null;
  error_message: string | null;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  cost_usd: number | null;
  request_group: string | null;
  retry_of: string | null;
  created_at: string;
}

export interface ProviderUsage {
  input_tokens: number | null;
  output_tokens: number | null;
  cost_usd: number | null;
  cost_available: boolean;
}

export interface ProviderResult {
  provider: string;
  model: string | null;
  status: "success" | "error";
  reply: string | null;
  error: {
    code: string;
    message: string;
    retryable: boolean;
    retry_after: number | null;
  } | null;
  duration_ms: number;
  usage: ProviderUsage | null;
}

export interface ConversationDetail extends ConversationSummary {
  messages: MessagePublic[];
}

export interface SendMessageResponse {
  user_message: MessagePublic;
  request_group: string;
  results: ProviderResult[];
  conversation: ConversationSummary;
}

export interface UsageSummary {
  requests_today: number;
  daily_limit: number;
  remaining_today: number;
  requests_this_month: number;
  input_tokens_this_month: number;
  output_tokens_this_month: number;
  spend_usd: number | null;
  spend_limit_usd: number | null;
  spend_remaining_usd: number | null;
  cost_available: boolean;
  unknown_cost_present: boolean;
  providers: Array<{
    provider: string;
    requests: number;
    input_tokens: number;
    output_tokens: number;
    cost_usd: number | null;
  }>;
}

export interface Preferences {
  theme: string;
  language: string;
  store_history: boolean;
  retention_days: number;
  reduce_motion: boolean;
}

export interface SessionInfo {
  id: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  ip_address: string | null;
  user_agent: string | null;
  current: boolean;
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  created_at: string;
  content_preview: string;
}

export interface KnowledgeDocumentList {
  documents: KnowledgeDocument[];
  total: number;
}

export interface Citation {
  document_id: string;
  title: string;
  snippet: string;
}

export interface KnowledgeAskResponse {
  answer: string;
  provider: string;
  model: string;
  citations: Citation[];
}

export interface Agent {
  id: string;
  name: string;
  description: string;
  instructions: string;
  provider_id: string;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface AgentList {
  agents: Agent[];
  total: number;
}

export interface AgentRunResponse {
  conversation_id: string;
  agent: Agent;
  result: ProviderResult;
}

export interface AdminUser {
  id: string;
  email: string;
  display_name: string | null;
  role: string;
  is_active: boolean;
  email_verified: boolean;
  created_at: string;
}

export interface AdminInvitation {
  id: string;
  email: string;
  role: string;
  created_at: string;
  expires_at: string;
  used_at: string | null;
  revoked_at: string | null;
  dev_token?: string | null;
}

export interface AdminInvitationList {
  invitations: AdminInvitation[];
  total: number;
}

export interface AdminUsage {
  users: number;
  requests_total: number;
  requests_today: number;
  input_tokens_total: number;
  output_tokens_total: number;
  cost_usd_total: number | null;
  cost_available: boolean;
}

export interface SystemInfo {
  name: string;
  version: string;
  environment: string;
  registration_enabled: boolean;
  minimum_age: number;
  registered_providers: number;
  limits: {
    daily_requests: number;
    requests_per_minute: number;
    max_request_bytes: number;
    monthly_spend_limit_usd: number | null;
  };
}
