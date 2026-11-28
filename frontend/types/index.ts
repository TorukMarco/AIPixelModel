export interface GenerateRequest {
  api_key: string;
  prompt: string;
}

export interface GeneratedImage {
  width: number;
  height: number;
  commands: Record<string, unknown>[];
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
