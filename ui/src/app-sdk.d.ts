// Minimal declarations for the host-provided @kirocrew/app-sdk (Kiro Crew 0.14.1). The host resolves the
// module at runtime through its import map; it is never bundled.
export interface AppApi {
  get<T = unknown>(path: string, init?: RequestInit): Promise<T>;
  post<T = unknown>(path: string, body?: unknown, init?: RequestInit): Promise<T>;
  del<T = unknown>(path: string, init?: RequestInit): Promise<T>;
}
export interface ChatLaunchOptions { agent?: string; message?: string; slotKey?: string; autoSend?: boolean }
export function useAppApi(): AppApi;
export function useNotify(): (message: string, opts?: { type?: "info" | "success" | "error" }) => void;
export function useChatLauncher(): { openChat: (opts?: ChatLaunchOptions) => void };
export function useNavigate(): (path: string) => void;
