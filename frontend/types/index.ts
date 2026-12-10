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
  api_key: string;
  prompt: string;
  size?: Resolution | null;
  provider?: ProviderChoice;
  model?: string;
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
}

export interface ModifyRequest {
  api_key: string;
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
