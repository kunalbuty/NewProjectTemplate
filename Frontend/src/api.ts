export type User = { id: number; email: string; display_name: string }
export type Dashboard = { project_name: string; message: string; user: User }

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      ...options,
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', ...options.headers },
    })
  } catch {
    throw new ApiError(
      0,
      'Unable to connect. Check your connection and try again.',
    )
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(
      response.status,
      body?.error?.message ?? 'Something went wrong. Please try again.',
    )
  }
  return response.status === 204 ? (undefined as T) : response.json()
}
