export type Resolution = 16 | 32 | 64;

export type ProviderChoice =
  | "auto"
  | "gemini"
  | "openai"
  | "openrouter"
  | "groq"
  | "anthropic"
  | "openai-compatible";

export interface GenerateRequest {
  api_key?: string | null;
  prompt: string;
  size?: Resolution | null;
  provider?: ProviderChoice;
  model?: string;
}

export interface AppConfig {
  mode: "demo" | "local";
  provider: string;
  model: string | null;
  model_available: boolean;
  model_message: string;
  server_key_configured: boolean;
  demo_available: boolean;
  guest_limit: number;
  remaining: number | null;
  provider_available: boolean;
}

export interface GeneratedImage {
  width: number;
  height: number;
  background: string | null;
  palette: string[] | null;
  art_direction: Record<string, string> | null;
  commands: Record<string, unknown>[];
  image_base64: string;
  mime_type: string;
  filename: string;
  remaining?: number | null;
  demo_mode?: boolean;
}

export interface ModifyRequest {
  api_key?: string | null;
  prompt: string;
  drawing: {
    width: number;
    height: number;
    background: string | null;
    palette: string[] | null;
    commands: Record<string, unknown>[];
  };
  image_base64: string;
  manual_edits: ManualEdit[];
  size?: Resolution | null;
  provider?: ProviderChoice;
  model?: string;
}

export interface ModifyResponse {
  width: number;
  height: number;
  palette?: string[] | null;
  applied_commands: Record<string, unknown>[];
  image_base64: string;
  mime_type: string;
  filename: string;
  remaining?: number | null;
  demo_mode?: boolean;
}

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
  };
}

export type EditorTool = "pencil" | "eraser" | "picker";

export interface ManualEdit {
  tool: EditorTool | "ai_patch";
  x?: number;
  y?: number;
  color?: string;
  detail: string;
}

// -- Pattern Engine (FASE 5a) ------------------------------------------------

export type PatternCategory =
  | "silhouette"
  | "character"
  | "head_face"
  | "eyes_expression"
  | "limbs"
  | "object"
  | "weapon_tool"
  | "vegetation"
  | "terrain"
  | "texture"
  | "shading_lighting"
  | "palette"
  | "cluster";

export type PatternOrigin = "manual" | "imported" | "extracted" | "generated";

export interface Pattern {
  id: string;
  category: PatternCategory;
  resolutions: Resolution[];
  palette: string[] | null;
  structure: {
    size: Resolution;
    commands: Record<string, unknown>[];
  };
  tags: string[];
  version: number;
  origin: PatternOrigin;
  quality_estimated: number;
}

// -- Learning Engine (FASE 5a) ----------------------------------------------

export type LearningSource =
  | "manual_edit"
  | "reference"
  | "generated"
  | "correction"
  | "rating";

export type LearningStatus = "accepted" | "rejected" | "pending";

export interface LearningEvent {
  id: string;
  source: LearningSource;
  status: LearningStatus;
  pattern_id: string | null;
  pattern: Pattern | null;
  notes: string | null;
  created_at: string;
}

export interface ExtractRequest {
  drawing: {
    width: number;
    height: number;
    background: string | null;
    palette: string[] | null;
    commands: Record<string, unknown>[];
  };
  id: string;
  category: PatternCategory;
  tags: string[];
  source?: Exclude<LearningSource, "rating">;
  notes?: string;
}

export interface ExtractResponse {
  pattern: Pattern;
  event: LearningEvent;
}

// -- Provider integration (FASE 5a) ------------------------------------------

export interface KeyVerification {
  valid: boolean;
  provider: string;
  model: string;
  message: string;
}

export interface FromTextRequest {
  prompt: string;
  size?: Resolution;
  max_patterns?: number;
}
